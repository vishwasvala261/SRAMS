"""
Geometry validation, SRID 4326 bounds verification, and deterministic segmentation
for OSM features extracted from hosted GeoParquet APIs.
"""

import json
import math
from typing import Dict, List, Optional, Tuple

from shapely import from_geojson, from_wkb, from_wkt, make_valid
from shapely.geometry import LineString, MultiLineString

from ..constants import (
    ASSESSMENT_UNVERIFIED,
    CONDITION_GREY,
    PRIORITY_UNASSESSED,
)
from ..geometry_utils import (
    create_stable_segment_key,
    line_bbox,
    split_line_into_equal_segments,
)
from ..segmentation import SegmentedRoadRecord
from .normalizer import NormalizedOsmWay


def decode_feature_geometry(raw_geom) -> Tuple[Optional[object], Optional[str]]:
    """Decode WKB bytes, GeoJSON str/dict, or WKT str into a validated WGS84 linear geometry."""
    if raw_geom is None:
        return None, "null_geometry"
    try:
        if isinstance(raw_geom, (bytes, bytearray, memoryview)):
            geom = from_wkb(bytes(raw_geom))
        elif isinstance(raw_geom, dict):
            geom = from_geojson(json.dumps(raw_geom))
        elif isinstance(raw_geom, str):
            text = raw_geom.strip()
            if text.startswith("{"):
                geom = from_geojson(text)
            else:
                geom = from_wkt(text)
        else:
            geom = raw_geom
    except Exception:
        return None, "malformed_geometry_encoding"

    if geom is None or geom.is_empty:
        return None, "empty_geometry"

    if not geom.is_valid:
        try:
            geom = make_valid(geom)
        except Exception:
            return None, "invalid_geometry"
        if geom is None or geom.is_empty or not geom.is_valid:
            return None, "invalid_geometry"

    if geom.geom_type not in {"LineString", "MultiLineString"}:
        return None, f"unsupported_geometry_type:{geom.geom_type}"

    min_lon, min_lat, max_lon, max_lat = geom.bounds
    coords_ok = (
        all(math.isfinite(v) for v in (min_lon, min_lat, max_lon, max_lat))
        and -180.0 <= min_lon <= 180.0
        and -180.0 <= max_lon <= 180.0
        and -90.0 <= min_lat <= 90.0
        and -90.0 <= max_lat <= 90.0
    )
    if not coords_ok:
        return None, "coordinates_out_of_wgs84_bounds"

    if geom.geom_type == "LineString" and len(geom.coords) < 2:
        return None, "degenerate_linestring"

    return geom, None


def _extract_linestrings(geom) -> List[LineString]:
    if isinstance(geom, LineString):
        return [geom] if len(geom.coords) >= 2 else []
    if isinstance(geom, MultiLineString):
        return [g for g in geom.geoms if isinstance(g, LineString) and len(g.coords) >= 2]
    return []


def segment_normalized_way(
    way: NormalizedOsmWay,
    geom,
    *,
    max_segment_length_m: float = 100.0,
) -> List[SegmentedRoadRecord]:
    """
    Split a validated WGS84 OSM way geometry into `<= max_segment_length_m` segments
    using deterministic coordinate anchors (when node IDs are absent from GeoParquet).
    All new segments start in explicit unassessed (`grey` / `unverified`) state.
    """
    lines = _extract_linestrings(geom)
    if not lines:
        return []

    raw_pieces: List[Tuple[LineString, float, str, str]] = []
    for line_idx, line in enumerate(lines):
        sub_pieces = split_line_into_equal_segments(line, max_segment_length_m=max_segment_length_m)
        if not sub_pieces:
            continue
        start_c = line.coords[0]
        end_c = line.coords[-1]
        start_anchor = f"xy:{line_idx}:{start_c[0]:.6f},{start_c[1]:.6f}"
        end_anchor = f"xy:{line_idx}:{end_c[0]:.6f},{end_c[1]:.6f}"
        for p_geom, p_len in sub_pieces:
            raw_pieces.append((p_geom, p_len, start_anchor, end_anchor))

    if not raw_pieces:
        return []

    piece_total = len(raw_pieces)
    way_ids_json = json.dumps([int(way.osm_id)])
    out: List[SegmentedRoadRecord] = []
    for piece_idx, (piece_geom, piece_len_m, s_anchor, e_anchor) in enumerate(raw_pieces):
        min_lon, min_lat, max_lon, max_lat = line_bbox(piece_geom)
        seg_key = create_stable_segment_key(
            osm_way_ids=[way.osm_id],
            start_anchor=s_anchor,
            end_anchor=e_anchor,
            piece_index=piece_idx,
            piece_total=piece_total,
        )
        out.append(
            SegmentedRoadRecord(
                segment_key=seg_key,
                primary_osm_way_id=way.osm_id,
                osm_way_ids_json=way_ids_json,
                road_name=way.road_name,
                road_ref=way.road_ref,
                highway=way.highway,
                network_layer=way.network_layer,
                surface=way.surface,
                smoothness=way.smoothness,
                width_m=way.width_m,
                lanes=way.lanes,
                maxspeed=way.maxspeed,
                oneway=way.oneway,
                access=way.access,
                bridge=way.bridge,
                tunnel=way.tunnel,
                layer=way.layer,
                service_type=way.service_type,
                wkt_geometry=piece_geom.wkt,
                min_lon=min_lon,
                min_lat=min_lat,
                max_lon=max_lon,
                max_lat=max_lat,
                segment_length_m=piece_len_m,
                start_node_id=None,
                end_node_id=None,
                node_ids_json="[]",
                raw_tags_json=way.raw_tags_json,
                condition=CONDITION_GREY,
                assessment_status=ASSESSMENT_UNVERIFIED,
                maintenance_priority=PRIORITY_UNASSESSED,
            )
        )
    return out
