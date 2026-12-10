"""Projected metric CRS helpers, segmentation math, and stable segment key generation."""

import hashlib
import math
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
from pyproj import CRS, Transformer
from shapely import transform as shapely_transform
from shapely.geometry import LineString

from .constants import SEGMENTATION_METHOD_VERSION

_WGS84 = CRS.from_epsg(4326)
_TO_UTM_CACHE: Dict[int, Transformer] = {}
_FROM_UTM_CACHE: Dict[int, Transformer] = {}


def utm_epsg_for_lon(lon: float, lat: float = 20.0) -> int:
    """Select the Northern-Hemisphere UTM zone EPSG code for Indian longitudes (zones 42N..47N)."""
    zone = int(math.floor((lon + 180.0) / 6.0)) + 1
    zone = max(41, min(zone, 48))
    return (32600 + zone) if lat >= 0 else (32700 + zone)


def _get_transformers(epsg: int) -> Tuple[Transformer, Transformer]:
    to_utm = _TO_UTM_CACHE.get(epsg)
    from_utm = _FROM_UTM_CACHE.get(epsg)
    if to_utm is None or from_utm is None:
        utm_crs = CRS.from_epsg(epsg)
        to_utm = Transformer.from_crs(_WGS84, utm_crs, always_xy=True)
        from_utm = Transformer.from_crs(utm_crs, _WGS84, always_xy=True)
        _TO_UTM_CACHE[epsg] = to_utm
        _FROM_UTM_CACHE[epsg] = from_utm
    return to_utm, from_utm


def _apply_transformer(geom, transformer: Transformer):
    return shapely_transform(
        geom,
        lambda coords: np.column_stack(transformer.transform(coords[:, 0], coords[:, 1])),
    )


def project_to_metric(geom):
    """Project a WGS84 geometry (lon, lat) into a local UTM metric CRS."""
    centroid = geom.centroid
    epsg = utm_epsg_for_lon(float(centroid.x), float(centroid.y))
    to_utm, from_utm = _get_transformers(epsg)
    return _apply_transformer(geom, to_utm), from_utm, epsg


def metric_length_m(geom) -> float:
    """Compute accurate metric length in metres for a WGS84 LineString."""
    if geom is None or geom.is_empty:
        return 0.0
    projected, _from_utm, _epsg = project_to_metric(geom)
    return float(projected.length)


def split_line_into_equal_segments(
    line: LineString, max_segment_length_m: float = 100.0
) -> List[Tuple[LineString, float]]:
    """
    Split a WGS84 LineString into pieces no longer than `max_segment_length_m` in a local
    projected metric CRS. Returns a list of `(wgs84_linestring, length_m)`.
    """
    if line is None or line.is_empty or len(line.coords) < 2:
        return []
    if max_segment_length_m <= 0:
        raise ValueError("max_segment_length_m must be positive")

    projected, from_utm, _epsg = project_to_metric(line)
    total_len = float(projected.length)
    if total_len <= 0.0:
        return []

    if total_len <= max_segment_length_m:
        return [(line, round(total_len, 3))]

    piece_count = max(1, int(math.ceil(total_len / max_segment_length_m)))
    piece_len = total_len / piece_count

    results: List[Tuple[LineString, float]] = []
    for idx in range(piece_count):
        start_d = idx * piece_len
        end_d = total_len if idx == piece_count - 1 else (idx + 1) * piece_len
        piece_proj = _substring_line(projected, start_d, end_d)
        if piece_proj is None or piece_proj.is_empty or len(piece_proj.coords) < 2:
            continue
        piece_wgs = _apply_transformer(piece_proj, from_utm)
        if not piece_wgs.is_valid or piece_wgs.is_empty or len(piece_wgs.coords) < 2:
            continue
        results.append((piece_wgs, round(float(piece_proj.length), 3)))
    return results


def _substring_line(line: LineString, start_dist: float, end_dist: float) -> Optional[LineString]:
    """Extract a sub-LineString between two distances along `line` (in metric CRS)."""
    if end_dist <= start_dist:
        return None
    coords = list(line.coords)
    if len(coords) < 2:
        return None

    out_coords: List[Tuple[float, float]] = []
    accum = 0.0

    for i in range(len(coords) - 1):
        p1 = coords[i][:2]
        p2 = coords[i + 1][:2]
        seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        if seg_len <= 0:
            continue
        seg_start = accum
        seg_end = accum + seg_len
        accum = seg_end

        if seg_end < start_dist:
            continue
        if seg_start > end_dist:
            break

        if not out_coords:
            if start_dist <= seg_start:
                out_coords.append((float(p1[0]), float(p1[1])))
            else:
                ratio = (start_dist - seg_start) / seg_len
                out_coords.append(
                    (
                        float(p1[0] + ratio * (p2[0] - p1[0])),
                        float(p1[1] + ratio * (p2[1] - p1[1])),
                    )
                )

        if seg_end <= end_dist:
            pt = (float(p2[0]), float(p2[1]))
            if pt != out_coords[-1]:
                out_coords.append(pt)
        else:
            ratio = (end_dist - seg_start) / seg_len
            pt = (
                float(p1[0] + ratio * (p2[0] - p1[0])),
                float(p1[1] + ratio * (p2[1] - p1[1])),
            )
            if pt != out_coords[-1]:
                out_coords.append(pt)
            break

    if len(out_coords) < 2:
        return None
    return LineString(out_coords)


def create_stable_segment_key(
    osm_way_ids: Sequence[int],
    start_anchor: str,
    end_anchor: str,
    piece_index: int = 0,
    piece_total: int = 1,
    method_version: str = SEGMENTATION_METHOD_VERSION,
) -> str:
    """
    Generate a deterministic SHA-256 segment key from source OSM way IDs, topological
    anchors, piece ordinal, and segmentation method version. Never uses random UUIDs.
    """
    ways_part = ",".join(str(int(w)) for w in sorted(set(osm_way_ids)))
    raw = f"{ways_part}|{start_anchor}|{end_anchor}|{piece_index}/{piece_total}|{method_version}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def line_bbox(geom) -> Tuple[float, float, float, float]:
    """Return `(min_lon, min_lat, max_lon, max_lat)`."""
    minx, miny, maxx, maxy = geom.bounds
    return float(minx), float(miny), float(maxx), float(maxy)


def haversine_distance_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great-circle distance in metres between two WGS84 points."""
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def point_to_line_distance_m(lon: float, lat: float, line_geom: LineString) -> float:
    """Projected metric distance from `(lon, lat)` to a WGS84 LineString."""
    from shapely.geometry import Point

    epsg = utm_epsg_for_lon(lon, lat)
    to_utm, _ = _get_transformers(epsg)
    pt_proj = _apply_transformer(Point(lon, lat), to_utm)
    line_proj = _apply_transformer(line_geom, to_utm)
    return float(pt_proj.distance(line_proj))


def local_bearing_deg(line_geom: LineString) -> float:
    """Compute rough overall forward bearing [0, 360) in degrees for a LineString."""
    coords = list(line_geom.coords)
    if len(coords) < 2:
        return 0.0
    lon1, lat1 = math.radians(coords[0][0]), math.radians(coords[0][1])
    lon2, lat2 = math.radians(coords[-1][0]), math.radians(coords[-1][1])
    dlon = lon2 - lon1
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0
