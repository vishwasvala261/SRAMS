"""
Mapbox Vector Tile (MVT) encoder service for pan-India viewport rendering.

Converts XYZ Web Mercator tiles -> WGS84 spatial queries -> zoom-dependent road class
filtering -> metric simplification & tile clipping -> `application/vnd.mapbox-vector-tile`.
Includes fast MySQL `ST_AsWKB` geometry decoding, persistent projected boundary caching,
single-flight tile generation (preventing cache stampedes), and non-blocking startup warmers.
"""

from collections import OrderedDict
import logging
import math
import threading
import time
from typing import Dict, List, Optional, Tuple

import mapbox_vector_tile
import numpy as np
from mapbox_vector_tile.encoder import on_invalid_geometry_make_valid
from shapely import (
    STRtree,
    clip_by_rect,
    from_wkb,
    from_wkt,
    make_valid,
    set_precision,
    simplify as shapely_simplify,
    transform as shapely_transform,
)
from shapely.errors import GEOSException
from shapely.geometry import MultiLineString, MultiPolygon, Polygon, box
from shapely.ops import linemerge
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..models.gis import AdminRegion, RoadSegment
from ..models.gis_types import bbox_filter_clause
from .constants import (
    NATIONAL_HIGHWAY_CLASSES,
    NATIONAL_ZOOM_MAX,
    REGIONAL_ARTERIAL_CLASSES,
    REGIONAL_HIGHWAY_CLASSES,
    REGIONAL_ZOOM_MAX,
)
from .national_overview import (
    build_national_overview,
    classify_region_intelligence,
    compute_activation_lookup,
    get_active_coverage_entries,
)
from .search_service import warm_search_metadata_cache

logger = logging.getLogger("srams.mvt")

_EARTH_HALF_CIRCUMFERENCE = 20037508.342789244
_WORLD_SPAN = _EARTH_HALF_CIRCUMFERENCE * 2.0
_WEBMERC_RADIUS = 6378137.0
_RAD_PER_DEG = math.pi / 180.0
_MAX_MERC_LAT = 85.05112878

_BOUNDARY_CACHE_LOCK = threading.Lock()
_REGION_3857_CACHE: Dict[Tuple[str, str, str], Tuple[float, object]] = {}
_BOUNDARY_CACHE_TTL_S = 1800.0

_MVT_CACHE_LOCK = threading.Lock()
_MVT_TILE_CACHE: "OrderedDict[Tuple[str, int, int, int, str, str, str, str, bool], Tuple[float, bytes]]" = OrderedDict()
_MVT_INFLIGHT: Dict[Tuple[str, int, int, int, str, str, str, str, bool], threading.Event] = {}
_MVT_CACHE_TTL_S = 180.0
_MVT_CACHE_MAX_ENTRIES = 512

_ARTERIAL_CACHE_LOCK = threading.Lock()
_ARTERIAL_BUILD_LOCK = threading.Lock()
_ARTERIAL_3857_CACHE: Dict[Tuple[str, str], Dict[str, object]] = {}
_ARTERIAL_CACHE_TTL_S = 1800.0
_ARTERIAL_MAX_ROWS = 60000


def _coords_4326_to_3857(coords: np.ndarray) -> np.ndarray:
    """Fast exact analytical WGS84 -> Web Mercator (EPSG:3857) vector transform."""
    lon_rad = coords[:, 0] * _RAD_PER_DEG
    lat_clamped = np.clip(coords[:, 1], -_MAX_MERC_LAT, _MAX_MERC_LAT)
    x = _WEBMERC_RADIUS * lon_rad
    y = _WEBMERC_RADIUS * np.log(np.tan((math.pi * 0.25) + (lat_clamped * (_RAD_PER_DEG * 0.5))))
    return np.column_stack((x, y))


def invalidate_mvt_tile_cache() -> None:
    """Clear encoded tile and arterial corridor caches after road assessments/reports."""
    with _MVT_CACHE_LOCK:
        _MVT_TILE_CACHE.clear()
    with _ARTERIAL_CACHE_LOCK:
        _ARTERIAL_3857_CACHE.clear()


def invalidate_mvt_boundary_cache() -> None:
    with _BOUNDARY_CACHE_LOCK:
        _REGION_3857_CACHE.clear()
    invalidate_mvt_tile_cache()


def validate_tile_coords(z: int, x: int, y: int) -> None:
    if z < 0 or z > 22:
        raise ValueError("Zoom level z must be between 0 and 22.")
    limit = 1 << z
    if x < 0 or x >= limit or y < 0 or y >= limit:
        raise ValueError("Tile coordinates x/y are out of range for zoom level.")


def tile_bounds_3857(z: int, x: int, y: int) -> Tuple[float, float, float, float]:
    """Return `(xmin, ymin, xmax, ymax)` in EPSG:3857 metres for XYZ tile `(z, x, y)`."""
    n = float(1 << z)
    tile_size = _WORLD_SPAN / n
    xmin = -_EARTH_HALF_CIRCUMFERENCE + x * tile_size
    xmax = xmin + tile_size
    ymax = _EARTH_HALF_CIRCUMFERENCE - y * tile_size
    ymin = ymax - tile_size
    return xmin, ymin, xmax, ymax


def tile_bounds_4326(z: int, x: int, y: int) -> Tuple[float, float, float, float]:
    """Return `(min_lon, min_lat, max_lon, max_lat)` in WGS84 degrees."""
    xmin, ymin, xmax, ymax = tile_bounds_3857(z, x, y)
    min_lon = (xmin / _WEBMERC_RADIUS) / _RAD_PER_DEG
    max_lon = (xmax / _WEBMERC_RADIUS) / _RAD_PER_DEG
    min_lat = (2.0 * math.atan(math.exp(ymin / _WEBMERC_RADIUS)) - math.pi * 0.5) / _RAD_PER_DEG
    max_lat = (2.0 * math.atan(math.exp(ymax / _WEBMERC_RADIUS)) - math.pi * 0.5) / _RAD_PER_DEG
    return (
        max(-180.0, float(min_lon)),
        max(-_MAX_MERC_LAT, float(min_lat)),
        min(180.0, float(max_lon)),
        min(_MAX_MERC_LAT, float(max_lat)),
    )


_LOCAL_RESIDENTIAL_CLASSES = REGIONAL_HIGHWAY_CLASSES | frozenset(
    {"residential", "unclassified", "living_street"}
)


def allowed_highways_for_zoom(z: int) -> Optional[frozenset]:
    """
    Return zoom-appropriate highway classes (`None` means all motorable classes):
    - z <= 6:  National corridors (motorway, trunk, primary + links)
    - z <= 9:  Regional arterials (+ secondary)
    - z <= 12: City / District network (+ tertiary; avoids 106k local/service smear)
    - z <= 14: Neighborhood & segment inspection view (+ residential, unclassified, living_street)
    - z >= 15: Street-level full detail (+ service, road driveways/alleys)
    """
    if z <= NATIONAL_ZOOM_MAX:
        return NATIONAL_HIGHWAY_CLASSES
    if z <= 9:
        return REGIONAL_ARTERIAL_CLASSES
    if z <= 12:
        return REGIONAL_HIGHWAY_CLASSES
    if z <= 14:
        return _LOCAL_RESIDENTIAL_CLASSES
    return None


def simplify_tolerance_3857(z: int) -> float:
    """One pixel in EPSG:3857 metres on a 256px tile (~156543 / 2^z * 0.75)."""
    return max(0.5, (156543.033928 / (2**z)) * 0.75)


def _extract_polygons(geom, min_area: float) -> List[Polygon]:
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom] if geom.area > min_area else []
    if hasattr(geom, "geoms"):
        out: List[Polygon] = []
        for sub in geom.geoms:
            out.extend(_extract_polygons(sub, min_area))
        return out
    return []


def _prepare_mvt_polygon(geom, grid_size: float):
    """Snap polygon to MVT grid precision and drop sub-pixel slivers before quantization."""
    if geom is None or geom.is_empty:
        return None
    snapped = make_valid(set_precision(geom, grid_size))
    polys = _extract_polygons(snapped, grid_size * grid_size)
    if not polys:
        return None
    return polys[0] if len(polys) == 1 else MultiPolygon(polys)


def _load_geometry(raw_geom, use_wkb: bool):
    if use_wkb:
        raw_bytes = bytes(raw_geom) if isinstance(raw_geom, (bytes, bytearray, memoryview)) else raw_geom
        return from_wkb(raw_bytes)
    return from_wkt(raw_geom)


def _decode_geoms_batch(raw_values: list, use_wkb: bool) -> np.ndarray:
    if not raw_values:
        return np.empty(0, dtype=object)
    if use_wkb:
        normalized = [bytes(v) if isinstance(v, (bytes, bytearray, memoryview)) else v for v in raw_values]
        return from_wkb(normalized, on_invalid="ignore")
    return from_wkt(raw_values, on_invalid="ignore")


def _clip_geom_rect(geom, xmin: float, ymin: float, xmax: float, ymax: float, fallback_box):
    try:
        return clip_by_rect(geom, xmin, ymin, xmax, ymax)
    except GEOSException:
        return geom.intersection(fallback_box)


def _clip_geom_array_rect(geoms_arr, xmin: float, ymin: float, xmax: float, ymax: float, fallback_box):
    if len(geoms_arr) == 0:
        return geoms_arr
    try:
        return clip_by_rect(geoms_arr, xmin, ymin, xmax, ymax)
    except GEOSException:
        return [_clip_geom_rect(g, xmin, ymin, xmax, ymax, fallback_box) for g in geoms_arr]


def _build_arterial_cache_locked(
    session: Session,
    cache_key: Tuple[str, str],
    network_layer: str,
) -> Optional[Dict[str, object]]:
    now_t = time.monotonic()
    with _ARTERIAL_CACHE_LOCK:
        hit = _ARTERIAL_3857_CACHE.get(cache_key)
        if hit and (now_t - hit["ts"]) < _ARTERIAL_CACHE_TTL_S:
            return None if hit.get("disabled") else hit

    stmt = (
        select(
            RoadSegment.primary_osm_way_id,
            RoadSegment.road_name,
            RoadSegment.highway,
            RoadSegment.condition,
            RoadSegment.maintenance_priority,
            RoadSegment.segment_length_m,
            RoadSegment.report_count,
            func.ST_AsWKB(RoadSegment.geometry, "axis-order=long-lat").label("geom_payload"),
        )
        .where(
            RoadSegment.active.is_(True),
            RoadSegment.network_layer == network_layer,
            RoadSegment.highway.in_(list(REGIONAL_HIGHWAY_CLASSES)),
        )
        .with_hint(RoadSegment, "FORCE INDEX (ix_road_segments_highway)", dialect_name="mysql")
        .limit(_ARTERIAL_MAX_ROWS + 1)
    )
    rows = session.execute(stmt).all()
    if len(rows) > _ARTERIAL_MAX_ROWS:
        entry = {"ts": now_t, "disabled": True}
        with _ARTERIAL_CACHE_LOCK:
            _ARTERIAL_3857_CACHE[cache_key] = entry
        return None

    geoms_wgs = _decode_geoms_batch([r.geom_payload for r in rows], True)
    geoms_3857 = shapely_transform(geoms_wgs, _coords_4326_to_3857) if len(geoms_wgs) else geoms_wgs

    grouped: Dict[Tuple[int, str, str, str], Dict[str, object]] = {}
    for row, g3857 in zip(rows, geoms_3857):
        if g3857 is None or g3857.is_empty:
            continue
        key = (
            int(row.primary_osm_way_id),
            row.highway,
            row.condition,
            row.maintenance_priority,
        )
        item = grouped.get(key)
        if item is None:
            grouped[key] = {
                "geoms": [g3857],
                "road_name": row.road_name or "",
                "highway": row.highway,
                "condition": row.condition,
                "priority": row.maintenance_priority,
                "length_m": float(row.segment_length_m),
                "report_count": int(row.report_count),
            }
        else:
            item["geoms"].append(g3857)
            item["length_m"] += float(row.segment_length_m)
            item["report_count"] += int(row.report_count)

    way_geoms: List[object] = []
    way_ids: List[int] = []
    road_names: List[str] = []
    highways: List[str] = []
    conditions: List[str] = []
    priorities: List[str] = []
    lengths_m: List[float] = []
    report_counts: List[int] = []

    for (way_id, hw, cond, prio), item in grouped.items():
        gs = item["geoms"]
        if len(gs) == 1:
            merged = gs[0]
        elif len(gs) <= 24:
            merged = linemerge(gs)
        else:
            merged = MultiLineString(gs)
        if merged is None or merged.is_empty:
            continue
        way_geoms.append(merged)
        way_ids.append(way_id)
        road_names.append(item["road_name"])
        highways.append(hw)
        conditions.append(cond)
        priorities.append(prio)
        lengths_m.append(round(item["length_m"], 1))
        report_counts.append(item["report_count"])

    geom_arr = np.array(way_geoms, dtype=object) if way_geoms else np.empty(0, dtype=object)
    tree = STRtree(geom_arr) if len(geom_arr) else None
    built = {
        "ts": time.monotonic(),
        "disabled": False,
        "geoms": geom_arr,
        "tree": tree,
        "way_ids": way_ids,
        "road_names": road_names,
        "highways": highways,
        "conditions": conditions,
        "priorities": priorities,
        "lengths_m": lengths_m,
        "report_counts": report_counts,
    }
    with _ARTERIAL_CACHE_LOCK:
        _ARTERIAL_3857_CACHE[cache_key] = built
    return built


def _get_or_build_arterial_cache(
    session: Session,
    dialect_name: str,
    db_key: str,
    network_layer: str,
) -> Optional[Dict[str, object]]:
    """
    Build a bounded, invalidated-on-write EPSG:3857 STRtree index of all `REGIONAL_HIGHWAY_CLASSES`
    ways for MySQL so any unseen z<=12 national/regional MVT tile skips multi-second cold MySQL
    full-metro reads and repeated Python linemerge work. Safely backs off if arterial rows > 60k.
    """
    if dialect_name != "mysql":
        return None
    cache_key = (db_key, network_layer)
    now_t = time.monotonic()
    with _ARTERIAL_CACHE_LOCK:
        hit = _ARTERIAL_3857_CACHE.get(cache_key)
        if hit and (now_t - hit["ts"]) < _ARTERIAL_CACHE_TTL_S:
            return None if hit.get("disabled") else hit
    with _ARTERIAL_BUILD_LOCK:
        return _build_arterial_cache_locked(session, cache_key, network_layer)


def generate_vector_tile(
    session: Session,
    dialect_name: str,
    z: int,
    x: int,
    y: int,
    condition_filter: Optional[str] = None,
    highway_filter: Optional[str] = None,
    priority_filter: Optional[str] = None,
    network_layer: str = "motorable",
    include_boundaries: bool = True,
    allowed_region_ids: Optional[List[str]] = None,
) -> bytes:
    """
    Query database spatial index for tile `(z, x, y)` and return an MVT protobuf payload
    containing `road_segments` (and optionally `admin_regions` at national/regional zoom).
    Uses per-key single-flight deduplication so concurrent bursts never duplicate tile work.
    """
    validate_tile_coords(z, x, y)

    bind = session.get_bind()
    db_key = f"{bind.dialect.name}:{bind.url.render_as_string(hide_password=True)}"
    allowed_key = tuple(sorted(str(r) for r in allowed_region_ids)) if allowed_region_ids is not None else None
    mvt_key = (
        db_key,
        int(z),
        int(x),
        int(y),
        str(condition_filter or ""),
        str(highway_filter or ""),
        str(priority_filter or ""),
        str(network_layer or "motorable"),
        bool(include_boundaries),
        allowed_key,
    )

    inflight_event = None
    is_owner = False
    while True:
        now_t = time.monotonic()
        with _MVT_CACHE_LOCK:
            hit_t = _MVT_TILE_CACHE.get(mvt_key)
            if hit_t and (now_t - hit_t[0]) < _MVT_CACHE_TTL_S:
                _MVT_TILE_CACHE.move_to_end(mvt_key)
                return hit_t[1]
            if hit_t:
                _MVT_TILE_CACHE.pop(mvt_key, None)
            existing_evt = _MVT_INFLIGHT.get(mvt_key)
            if existing_evt is None:
                inflight_event = threading.Event()
                _MVT_INFLIGHT[mvt_key] = inflight_event
                is_owner = True
                break
        # Another request is already generating this exact tile; wait once instead of duplicating work
        existing_evt.wait(timeout=15.0)
        with _MVT_CACHE_LOCK:
            hit_after = _MVT_TILE_CACHE.get(mvt_key)
            if hit_after:
                _MVT_TILE_CACHE.move_to_end(mvt_key)
                return hit_after[1]

    try:
        encoded = _compute_vector_tile(
            session=session,
            dialect_name=dialect_name,
            db_key=db_key,
            z=z,
            x=x,
            y=y,
            condition_filter=condition_filter,
            highway_filter=highway_filter,
            priority_filter=priority_filter,
            network_layer=network_layer,
            include_boundaries=include_boundaries,
            allowed_region_ids=allowed_region_ids,
        )
        with _MVT_CACHE_LOCK:
            if mvt_key in _MVT_TILE_CACHE:
                _MVT_TILE_CACHE.move_to_end(mvt_key)
            _MVT_TILE_CACHE[mvt_key] = (time.monotonic(), encoded)
            while len(_MVT_TILE_CACHE) > _MVT_CACHE_MAX_ENTRIES:
                _MVT_TILE_CACHE.popitem(last=False)
        return encoded
    finally:
        if is_owner and inflight_event is not None:
            with _MVT_CACHE_LOCK:
                _MVT_INFLIGHT.pop(mvt_key, None)
            inflight_event.set()


def _compute_vector_tile(
    *,
    session: Session,
    dialect_name: str,
    db_key: str,
    z: int,
    x: int,
    y: int,
    condition_filter: Optional[str],
    highway_filter: Optional[str],
    priority_filter: Optional[str],
    network_layer: str,
    include_boundaries: bool,
    allowed_region_ids: Optional[List[str]] = None,
) -> bytes:
    bounds_3857 = tile_bounds_3857(z, x, y)
    bounds_4326 = tile_bounds_4326(z, x, y)
    min_lon, min_lat, max_lon, max_lat = bounds_4326

    span = bounds_3857[2] - bounds_3857[0]
    buf = span * 0.02
    cxmin = bounds_3857[0] - buf
    cymin = bounds_3857[1] - buf
    cxmax = bounds_3857[2] + buf
    cymax = bounds_3857[3] + buf
    clip_box_3857 = box(cxmin, cymin, cxmax, cymax)
    tolerance = simplify_tolerance_3857(z)

    use_mysql_wkb = dialect_name == "mysql"
    zoom_classes = allowed_highways_for_zoom(z)

    requested_classes: Optional[List[str]] = None
    if highway_filter:
        requested = [h.strip() for h in highway_filter.split(",") if h.strip()]
        if zoom_classes is not None and z <= 9:
            requested = [h for h in requested if h in zoom_classes]
        requested_classes = requested
    elif zoom_classes is not None:
        requested_classes = list(zoom_classes)

    conds = [c.strip().lower() for c in condition_filter.split(",") if c.strip()] if condition_filter else None
    prios = [p.strip().lower() for p in priority_filter.split(",") if p.strip()] if priority_filter else None

    road_features: List[Dict[str, object]] = []
    used_arterial_cache = False

    if (
        z <= 12
        and use_mysql_wkb
        and requested_classes is not None
        and (len(requested_classes) == 0 or set(requested_classes).issubset(REGIONAL_HIGHWAY_CLASSES))
    ):
        arterial_cache = (
            _get_or_build_arterial_cache(session, dialect_name, db_key, network_layer)
            if requested_classes
            else None
        )
        if arterial_cache is not None or len(requested_classes) == 0:
            used_arterial_cache = True
            if arterial_cache is not None and arterial_cache["tree"] is not None:
                allowed_hw_set = set(requested_classes)
                cond_set = set(conds) if conds else None
                prio_set = set(prios) if prios else None
                cand_indices = arterial_cache["tree"].query(clip_box_3857)

                geoms_arr = arterial_cache["geoms"]
                hw_arr = arterial_cache["highways"]
                cond_arr = arterial_cache["conditions"]
                prio_arr = arterial_cache["priorities"]
                wid_arr = arterial_cache["way_ids"]
                name_arr = arterial_cache["road_names"]
                len_arr = arterial_cache["lengths_m"]
                rep_arr = arterial_cache["report_counts"]

                filtered_indices = [
                    int(i)
                    for i in cand_indices
                    if hw_arr[i] in allowed_hw_set
                    and (cond_set is None or cond_arr[i] in cond_set)
                    and (prio_set is None or prio_arr[i] in prio_set)
                ]
                if filtered_indices:
                    matched_geoms = geoms_arr[filtered_indices]
                    simp_geoms = shapely_simplify(matched_geoms, tolerance=tolerance, preserve_topology=True)
                    clipped_geoms = _clip_geom_array_rect(simp_geoms, cxmin, cymin, cxmax, cymax, clip_box_3857)
                    if prio_set is None:
                        grouped_out: Dict[Tuple[int, str, str], Dict[str, object]] = {}
                        for idx, cg in zip(filtered_indices, clipped_geoms):
                            if cg is None or cg.is_empty:
                                continue
                            gk = (wid_arr[idx], hw_arr[idx], cond_arr[idx])
                            item = grouped_out.get(gk)
                            if item is None:
                                grouped_out[gk] = {
                                    "geoms": [cg],
                                    "road_name": name_arr[idx],
                                    "highway": hw_arr[idx],
                                    "condition": cond_arr[idx],
                                    "length_m": float(len_arr[idx]),
                                    "report_count": int(rep_arr[idx]),
                                }
                            else:
                                item["geoms"].append(cg)
                                item["length_m"] += float(len_arr[idx])
                                item["report_count"] += int(rep_arr[idx])
                        for (wid, hw, cond), item in grouped_out.items():
                            gs = item["geoms"]
                            geom_out = gs[0] if len(gs) == 1 else MultiLineString(gs)
                            road_features.append(
                                {
                                    "geometry": geom_out,
                                    "properties": {
                                        "osm_way_id": wid,
                                        "road_name": item["road_name"],
                                        "highway": hw,
                                        "condition": cond,
                                        "segment_length_m": round(item["length_m"], 1),
                                        "report_count": item["report_count"],
                                    },
                                }
                            )
                    else:
                        for idx, cg in zip(filtered_indices, clipped_geoms):
                            if cg is None or cg.is_empty:
                                continue
                            road_features.append(
                                {
                                    "geometry": cg,
                                    "properties": {
                                        "osm_way_id": wid_arr[idx],
                                        "road_name": name_arr[idx],
                                        "highway": hw_arr[idx],
                                        "condition": cond_arr[idx],
                                        "segment_length_m": round(float(len_arr[idx]), 1),
                                        "report_count": int(rep_arr[idx]),
                                    },
                                }
                            )

    if not used_arterial_cache:
        geom_expr = (
            func.ST_AsWKB(RoadSegment.geometry, "axis-order=long-lat")
            if use_mysql_wkb
            else RoadSegment.geometry
        )

        stmt = select(
            RoadSegment.segment_id,
            RoadSegment.primary_osm_way_id,
            RoadSegment.road_name,
            RoadSegment.highway,
            RoadSegment.condition,
            RoadSegment.assessment_status,
            RoadSegment.maintenance_priority,
            RoadSegment.segment_length_m,
            RoadSegment.report_count,
            geom_expr.label("geom_payload"),
        ).where(
            RoadSegment.active.is_(True),
            RoadSegment.network_layer == network_layer,
            bbox_filter_clause(RoadSegment, min_lon, min_lat, max_lon, max_lat, dialect_name),
        )
        if allowed_region_ids is not None:
            stmt = stmt.where(
                or_(
                    RoadSegment.country_region_id.in_(allowed_region_ids),
                    RoadSegment.state_region_id.in_(allowed_region_ids),
                    RoadSegment.district_region_id.in_(allowed_region_ids),
                    RoadSegment.subdistrict_region_id.in_(allowed_region_ids),
                    RoadSegment.municipality_region_id.in_(allowed_region_ids),
                )
            )
        if use_mysql_wkb:
            if z <= REGIONAL_ZOOM_MAX:
                stmt = stmt.with_hint(RoadSegment, "FORCE INDEX (ix_road_segments_highway)", dialect_name="mysql")
            else:
                stmt = stmt.with_hint(RoadSegment, "FORCE INDEX (sx_road_segments_geometry)", dialect_name="mysql")

        if requested_classes is not None:
            if requested_classes:
                stmt = stmt.where(RoadSegment.highway.in_(requested_classes))
            else:
                stmt = stmt.where(RoadSegment.highway == "__none__")

        if conds:
            stmt = stmt.where(RoadSegment.condition.in_(conds))

        if prios:
            stmt = stmt.where(RoadSegment.maintenance_priority.in_(prios))

        rows = session.execute(stmt).all()
        geoms_wgs = _decode_geoms_batch([r.geom_payload for r in rows], use_mysql_wkb)
        valid_mask = [g is not None and not g.is_empty for g in geoms_wgs]
        if any(valid_mask):
            clean_rows = [r for r, ok in zip(rows, valid_mask) if ok]
            clean_wgs = np.array([g for g, ok in zip(geoms_wgs, valid_mask) if ok], dtype=object)
            geoms_3857 = shapely_transform(clean_wgs, _coords_4326_to_3857)

            if z <= 13:
                grouped: Dict[Tuple[int, str, str], Dict[str, object]] = {}
                for row, g3857 in zip(clean_rows, geoms_3857):
                    key = (int(row.primary_osm_way_id), row.highway, row.condition)
                    entry = grouped.get(key)
                    if entry is None:
                        grouped[key] = {
                            "geoms": [g3857],
                            "road_name": row.road_name or "",
                            "highway": row.highway,
                            "condition": row.condition,
                            "length_m": float(row.segment_length_m),
                            "report_count": int(row.report_count),
                        }
                    else:
                        entry["geoms"].append(g3857)
                        entry["length_m"] += float(row.segment_length_m)
                        entry["report_count"] += int(row.report_count)

                merged_items: List[Tuple[Tuple[int, str, str], Dict[str, object], object]] = []
                for key, entry in grouped.items():
                    gs = entry["geoms"]
                    merged = gs[0] if len(gs) == 1 else (linemerge(gs) if len(gs) <= 24 else MultiLineString(gs))
                    merged_items.append((key, entry, merged))

                if merged_items:
                    merged_arr = np.array([m[2] for m in merged_items], dtype=object)
                    simp_arr = shapely_simplify(merged_arr, tolerance=tolerance, preserve_topology=True)
                    clipped_arr = _clip_geom_array_rect(simp_arr, cxmin, cymin, cxmax, cymax, clip_box_3857)
                    for (way_id, _hw, _cond), entry, clipped in zip(
                        [m[0] for m in merged_items],
                        [m[1] for m in merged_items],
                        clipped_arr,
                    ):
                        if clipped is None or clipped.is_empty:
                            continue
                        road_features.append(
                            {
                                "geometry": clipped,
                                "properties": {
                                    "osm_way_id": way_id,
                                    "road_name": entry["road_name"],
                                    "highway": entry["highway"],
                                    "condition": entry["condition"],
                                    "segment_length_m": round(entry["length_m"], 1),
                                    "report_count": entry["report_count"],
                                },
                            }
                        )
            else:
                proc_arr = (
                    shapely_simplify(geoms_3857, tolerance=tolerance, preserve_topology=True)
                    if tolerance > 1.0
                    else geoms_3857
                )
                clipped_arr = _clip_geom_array_rect(proc_arr, cxmin, cymin, cxmax, cymax, clip_box_3857)
                for row, clipped in zip(clean_rows, clipped_arr):
                    if clipped is None or clipped.is_empty:
                        continue
                    road_features.append(
                        {
                            "geometry": clipped,
                            "properties": {
                                "segment_id": row.segment_id,
                                "road_name": row.road_name or "",
                                "highway": row.highway,
                                "condition": row.condition,
                                "assessment_status": row.assessment_status,
                                "maintenance_priority": row.maintenance_priority,
                                "segment_length_m": round(float(row.segment_length_m), 1),
                                "report_count": int(row.report_count),
                            },
                        }
                    )

    layers = [{"name": "road_segments", "features": road_features}]

    if include_boundaries and z <= 13:
        if z <= NATIONAL_ZOOM_MAX:
            band = "national"
            target_types = ("country", "state", "union_territory")
            band_tol = max(simplify_tolerance_3857(NATIONAL_ZOOM_MAX), 2500.0)
        elif z <= 9:
            band = "state_district"
            target_types = ("state", "union_territory", "district")
            band_tol = max(simplify_tolerance_3857(9), 450.0)
        else:
            band = "district_muni"
            target_types = ("district", "municipality")
            band_tol = max(simplify_tolerance_3857(11), 120.0)

        activation_lookup = compute_activation_lookup(session)

        # Query indexed bounding-box columns directly to avoid loading multi-MB polygon BLOBs on cache hits
        meta_stmt = select(
            AdminRegion.region_id,
            AdminRegion.name,
            AdminRegion.region_type,
            AdminRegion.lgd_code,
            AdminRegion.lgd_match_status,
            AdminRegion.verification_status,
            AdminRegion.activation_status,
        ).where(
            AdminRegion.region_type.in_(target_types),
            AdminRegion.min_lon <= max_lon,
            AdminRegion.max_lon >= min_lon,
            AdminRegion.min_lat <= max_lat,
            AdminRegion.max_lat >= min_lat,
        )
        reg_metas = session.execute(meta_stmt).all()

        cached_geoms: Dict[str, object] = {}
        missing_ids: List[str] = []
        now_b = time.monotonic()
        with _BOUNDARY_CACHE_LOCK:
            for reg in reg_metas:
                ckey = (db_key, band, str(reg.region_id))
                hit = _REGION_3857_CACHE.get(ckey)
                if hit and (now_b - hit[0]) < _BOUNDARY_CACHE_TTL_S:
                    cached_geoms[str(reg.region_id)] = hit[1]
                else:
                    missing_ids.append(str(reg.region_id))

        if missing_ids:
            b_geom_col = (
                func.ST_AsWKB(AdminRegion.geometry, "axis-order=long-lat")
                if use_mysql_wkb
                else AdminRegion.geometry
            )
            geom_rows = session.execute(
                select(AdminRegion.region_id, b_geom_col).where(
                    AdminRegion.region_id.in_(missing_ids)
                )
            ).all()
            raw_wgs = _decode_geoms_batch([row[1] for row in geom_rows], use_mysql_wkb)
            proj_arr = shapely_transform(raw_wgs, _coords_4326_to_3857) if len(raw_wgs) else raw_wgs
            newly_built: Dict[str, object] = {}
            for (rid, _raw_geom), proj in zip(geom_rows, proj_arr):
                if proj is None or proj.is_empty:
                    continue
                try:
                    r_3857 = proj.simplify(band_tol, preserve_topology=(z > 9))
                    if r_3857.is_empty and z <= 9:
                        r_3857 = proj.simplify(band_tol, preserve_topology=True)
                    if not r_3857.is_empty and not r_3857.is_valid:
                        r_3857 = make_valid(r_3857)
                    if not r_3857.is_empty:
                        newly_built[str(rid)] = r_3857
                except Exception:
                    continue
            with _BOUNDARY_CACHE_LOCK:
                for rid, g3857 in newly_built.items():
                    _REGION_3857_CACHE[(db_key, band, rid)] = (now_b, g3857)
                    cached_geoms[rid] = g3857

        grid_size = max(1.0, span / 4096.0)
        reg_features: List[Dict[str, object]] = []
        for reg in reg_metas:
            r_3857 = cached_geoms.get(str(reg.region_id))
            if r_3857 is None:
                continue
            try:
                raw_clipped = _clip_geom_rect(r_3857, cxmin, cymin, cxmax, cymax, clip_box_3857)
                clipped = _prepare_mvt_polygon(raw_clipped, grid_size)
                if clipped is None or clipped.is_empty:
                    continue
            except Exception:
                continue

            intel = classify_region_intelligence(
                region_id=reg.region_id,
                region_type=reg.region_type,
                activation_status=reg.activation_status,
                verification_status=reg.verification_status,
                lgd_match_status=reg.lgd_match_status,
                lookup=activation_lookup,
            )
            reg_features.append(
                {
                    "geometry": clipped,
                    "properties": {
                        "region_id": reg.region_id,
                        "name": reg.name,
                        "region_type": reg.region_type,
                        "lgd_code": reg.lgd_code or "",
                        "lgd_match_status": reg.lgd_match_status,
                        "verification_status": reg.verification_status,
                        "activation_status": reg.activation_status,
                        "intelligence_tier": intel["intelligence_tier"],
                        "has_active_roads": bool(intel["has_active_roads"]),
                        "active_segment_count": int(intel["active_segment_count"]),
                    },
                }
            )
        if reg_features:
            layers.append({"name": "admin_regions", "features": reg_features})

    return mapbox_vector_tile.encode(
        layers,
        default_options={
            "quantize_bounds": bounds_3857,
            "extents": 4096,
            "y_coord_down": False,
            "on_invalid_geometry": on_invalid_geometry_make_valid,
        },
    )


def prewarm_gis_caches(database) -> None:
    """
    Warm overview, active-coverage polygons, arterial corridor index, and primary India overview
    MVT tile cleanly at startup so first regional & national requests run well below 1.5 s.
    """
    if database is None or not database.is_configured:
        return
    try:
        t0 = time.perf_counter()
        with database.session() as session:
            bind = session.get_bind()
            dialect = bind.dialect.name
            db_key = f"{dialect}:{bind.url.render_as_string(hide_password=True)}"
            build_national_overview(session, use_cache=True)
            get_active_coverage_entries(session, use_cache=True)
            warm_search_metadata_cache(session)
            _get_or_build_arterial_cache(session, dialect, db_key, "motorable")
            generate_vector_tile(session, dialect, 5, 22, 14)
        logger.info("Prewarmed GIS overview, coverage, arterial & MVT cache in %.1f ms", (time.perf_counter() - t0) * 1000)
    except Exception as exc:
        logger.debug("Skipped GIS cache prewarm (%s)", type(exc).__name__)
