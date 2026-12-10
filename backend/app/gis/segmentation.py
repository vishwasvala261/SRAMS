"""
Topology-aware OSM road segmentation engine.

Splits OSM ways at true shared topological junction nodes (never at non-noded
overpass/underpass crossings) and breaks long edges into uniform pieces up to
`max_segment_length_m` (default 100 m) in a local UTM metric CRS.
"""

import json
from collections import Counter
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from shapely.geometry import LineString
from shapely.ops import linemerge

from .constants import (
    ASSESSMENT_UNVERIFIED,
    CONDITION_GREY,
    PRIORITY_UNASSESSED,
    classify_network_layer,
)
from .geometry_utils import (
    create_stable_segment_key,
    line_bbox,
    metric_length_m,
    split_line_into_equal_segments,
)
from .search_normalizer import METADATA_TAG_KEYS


@dataclass
class ExtractedRoadWay:
    osm_way_id: int
    node_ids: List[int]
    coords: List[Tuple[float, float]]  # [(lon, lat), ...]
    tags: Dict[str, str]


@dataclass
class SegmentedRoadRecord:
    segment_key: str
    primary_osm_way_id: int
    osm_way_ids_json: str
    road_name: Optional[str]
    road_ref: Optional[str]
    highway: str
    network_layer: str
    surface: Optional[str]
    smoothness: Optional[str]
    width_m: Optional[float]
    lanes: Optional[int]
    maxspeed: Optional[str]
    oneway: Optional[str]
    access: Optional[str]
    bridge: Optional[str]
    tunnel: Optional[str]
    layer: Optional[int]
    service_type: Optional[str]
    wkt_geometry: str
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float
    segment_length_m: float
    start_node_id: Optional[int]
    end_node_id: Optional[int]
    node_ids_json: str
    raw_tags_json: str
    condition: str = CONDITION_GREY
    assessment_status: str = ASSESSMENT_UNVERIFIED
    maintenance_priority: str = PRIORITY_UNASSESSED


def _parse_optional_int(raw: Optional[str]) -> Optional[int]:
    if not raw:
        return None
    try:
        return int(str(raw).strip().split(";")[0])
    except (ValueError, TypeError):
        return None


def _parse_optional_width_m(raw: Optional[str]) -> Optional[float]:
    if not raw:
        return None
    text = str(raw).strip().lower().replace("metres", "").replace("meters", "").replace("m", "").strip()
    try:
        val = float(text.split(";")[0])
        return val if val > 0 else None
    except (ValueError, TypeError):
        return None


def compute_junction_nodes(ways: Iterable[ExtractedRoadWay]) -> set:
    """
    Identify true network junctions by counting node occurrences across ways.
    Wait: a node appearing at the interior of a way and shared with another way (degree >= 2)
    represents an actual OSM topological intersection, preserving bridges/tunnels that
    cross geometrically without sharing a node.
    """
    counts: Counter = Counter()
    for way in ways:
        # Count unique nodes per way (except closed loops where endpoint repeats)
        for nid in set(way.node_ids):
            counts[nid] += 1
        # Also if a single way loops back onto one of its own interior nodes, that node is a junction
        if len(way.node_ids) > 2 and way.node_ids[0] == way.node_ids[-1]:
            counts[way.node_ids[0]] += 1
    return {nid for nid, cnt in counts.items() if cnt >= 2}


def split_way_at_junctions(
    way: ExtractedRoadWay, junction_nodes: set
) -> List[Tuple[int, int, List[int], List[Tuple[float, float]]]]:
    """
    Split a single way into topological edges at internal junction nodes.
    Returns `[(start_node_id, end_node_id, edge_node_ids, edge_coords), ...]`.
    """
    n = len(way.node_ids)
    if n < 2 or len(way.coords) != n:
        return []

    edges: List[Tuple[int, int, List[int], List[Tuple[float, float]]]] = []
    start_idx = 0
    for idx in range(1, n - 1):
        if way.node_ids[idx] in junction_nodes:
            sub_nids = way.node_ids[start_idx : idx + 1]
            sub_coords = way.coords[start_idx : idx + 1]
            if len(sub_coords) >= 2:
                edges.append((sub_nids[0], sub_nids[-1], sub_nids, sub_coords))
            start_idx = idx

    sub_nids = way.node_ids[start_idx:]
    sub_coords = way.coords[start_idx:]
    if len(sub_coords) >= 2:
        edges.append((sub_nids[0], sub_nids[-1], sub_nids, sub_coords))
    return edges


def _extract_way_attributes(osm_way_id: int, tags: Dict[str, str]) -> Optional[Dict[str, object]]:
    highway = str(tags.get("highway", "")).strip()
    if not highway:
        return None
    road_name = (
        tags.get("name")
        or tags.get("name:en")
        or tags.get("alt_name")
        or tags.get("official_name")
        or None
    )
    if road_name:
        road_name = str(road_name).strip()[:255] or None

    preserved_tags = {k: tags[k] for k in METADATA_TAG_KEYS if k in tags}
    return {
        "primary_osm_way_id": int(osm_way_id),
        "osm_way_ids_json": json.dumps([int(osm_way_id)]),
        "road_name": road_name,
        "road_ref": str(tags["ref"]).strip()[:64] if tags.get("ref") else None,
        "highway": highway,
        "network_layer": classify_network_layer(highway),
        "surface": str(tags["surface"]).strip()[:64] if tags.get("surface") else None,
        "smoothness": str(tags["smoothness"]).strip()[:64] if tags.get("smoothness") else None,
        "width_m": _parse_optional_width_m(tags.get("width")),
        "lanes": _parse_optional_int(tags.get("lanes")),
        "maxspeed": str(tags["maxspeed"]).strip()[:32] if tags.get("maxspeed") else None,
        "oneway": str(tags["oneway"]).strip()[:16] if tags.get("oneway") else None,
        "access": str(tags["access"]).strip()[:64] if tags.get("access") else None,
        "bridge": str(tags["bridge"]).strip()[:32] if tags.get("bridge") else None,
        "tunnel": str(tags["tunnel"]).strip()[:32] if tags.get("tunnel") else None,
        "layer": _parse_optional_int(tags.get("layer")),
        "service_type": str(tags["service"]).strip()[:64] if tags.get("service") else None,
        "raw_tags_json": json.dumps(preserved_tags, ensure_ascii=False, sort_keys=True),
    }


def _emit_edge_segments(
    attrs: Dict[str, object],
    edge_coords: Sequence[Tuple[float, float]],
    edge_nids: Sequence[int],
    start_anchor: str,
    end_anchor: str,
    max_segment_length_m: float,
) -> List[SegmentedRoadRecord]:
    try:
        line = LineString(edge_coords)
    except Exception:
        return []
    if not line.is_valid or line.is_empty:
        return []

    pieces = split_line_into_equal_segments(line, max_segment_length_m=max_segment_length_m)
    if not pieces:
        return []

    piece_total = len(pieces)
    edge_nids_json = json.dumps([int(n) for n in edge_nids])
    start_nid = int(edge_nids[0]) if edge_nids and int(edge_nids[0]) > 0 else None
    end_nid = int(edge_nids[-1]) if edge_nids and int(edge_nids[-1]) > 0 else None
    osm_way_id = int(attrs["primary_osm_way_id"])

    out: List[SegmentedRoadRecord] = []
    for piece_idx, (piece_geom, piece_len_m) in enumerate(pieces):
        min_lon, min_lat, max_lon, max_lat = line_bbox(piece_geom)
        seg_key = create_stable_segment_key(
            osm_way_ids=[osm_way_id],
            start_anchor=start_anchor,
            end_anchor=end_anchor,
            piece_index=piece_idx,
            piece_total=piece_total,
        )
        out.append(
            SegmentedRoadRecord(
                segment_key=seg_key,
                primary_osm_way_id=osm_way_id,
                osm_way_ids_json=str(attrs["osm_way_ids_json"]),
                road_name=attrs["road_name"],
                road_ref=attrs["road_ref"],
                highway=str(attrs["highway"]),
                network_layer=str(attrs["network_layer"]),
                surface=attrs["surface"],
                smoothness=attrs["smoothness"],
                width_m=attrs["width_m"],
                lanes=attrs["lanes"],
                maxspeed=attrs["maxspeed"],
                oneway=attrs["oneway"],
                access=attrs["access"],
                bridge=attrs["bridge"],
                tunnel=attrs["tunnel"],
                layer=attrs["layer"],
                service_type=attrs["service_type"],
                wkt_geometry=piece_geom.wkt,
                min_lon=min_lon,
                min_lat=min_lat,
                max_lon=max_lon,
                max_lat=max_lat,
                segment_length_m=piece_len_m,
                start_node_id=start_nid if piece_idx == 0 else None,
                end_node_id=end_nid if piece_idx == piece_total - 1 else None,
                node_ids_json=edge_nids_json,
                raw_tags_json=str(attrs["raw_tags_json"]),
            )
        )
    return out


def segment_way(
    way: ExtractedRoadWay,
    junction_nodes: set,
    max_segment_length_m: float = 100.0,
) -> List[SegmentedRoadRecord]:
    """Segment one `ExtractedRoadWay` into valid, length-bounded, stably keyed road segments."""
    attrs = _extract_way_attributes(way.osm_way_id, way.tags)
    if attrs is None:
        return []

    edges = split_way_at_junctions(way, junction_nodes)
    if not edges:
        return []

    segments: List[SegmentedRoadRecord] = []
    for edge_ord, (start_nid, end_nid, edge_nids, edge_coords) in enumerate(edges):
        segments.extend(
            _emit_edge_segments(
                attrs=attrs,
                edge_coords=edge_coords,
                edge_nids=edge_nids,
                start_anchor=f"n:{start_nid}:e{edge_ord}",
                end_anchor=f"n:{end_nid}:e{edge_ord}",
                max_segment_length_m=max_segment_length_m,
            )
        )
    return segments


def segment_road_network(
    ways: Sequence[ExtractedRoadWay],
    max_segment_length_m: float = 100.0,
) -> List[SegmentedRoadRecord]:
    """Segment a partition/batch of `ExtractedRoadWay` records."""
    junction_nodes = compute_junction_nodes(ways)
    output: List[SegmentedRoadRecord] = []
    for way in ways:
        output.extend(
            segment_way(way, junction_nodes, max_segment_length_m=max_segment_length_m)
        )
    return output


@dataclass
class ClippedRoadPart:
    osm_way_id: int
    part_index: int
    was_clipped: bool
    node_ids: List[int]  # 0 indicates a boundary-clipped synthetic vertex
    coords: List[Tuple[float, float]]
    tags: Dict[str, str]
    global_junction_nodes: set


def _extract_linestring_geoms(geom) -> List[LineString]:
    if geom is None or geom.is_empty:
        return []
    gtype = geom.geom_type
    if gtype == "LineString":
        return [geom] if len(geom.coords) >= 2 else []
    if gtype == "MultiLineString":
        merged = linemerge(geom)
        if merged.geom_type == "LineString":
            return [merged] if len(merged.coords) >= 2 else []
        return [g for g in getattr(merged, "geoms", []) if g.geom_type == "LineString" and len(g.coords) >= 2]
    if gtype == "GeometryCollection":
        out: List[LineString] = []
        for sub in geom.geoms:
            out.extend(_extract_linestring_geoms(sub))
        return out
    return []


def clip_way_to_boundary(
    way: ExtractedRoadWay,
    boundary_geom,
    global_junction_nodes: Optional[set] = None,
    min_clipped_length_m: float = 0.5,
) -> List[ClippedRoadPart]:
    """
    Clip an `ExtractedRoadWay` strictly to `boundary_geom` and validate resulting
    `LineString` geometries in WGS84 and projected metric CRS.
    """
    if len(way.coords) < 2 or len(way.coords) != len(way.node_ids):
        return []
    try:
        line = LineString(way.coords)
    except Exception:
        return []
    if not line.is_valid or line.is_empty:
        return []

    b_minx, b_miny, b_maxx, b_maxy = boundary_geom.bounds
    l_minx, l_miny, l_maxx, l_maxy = line.bounds
    if l_maxx < b_minx or l_minx > b_maxx or l_maxy < b_miny or l_miny > b_maxy:
        return []

    gj = set(global_junction_nodes or ())
    if boundary_geom.covers(line):
        return [
            ClippedRoadPart(
                osm_way_id=int(way.osm_way_id),
                part_index=0,
                was_clipped=False,
                node_ids=[int(n) for n in way.node_ids],
                coords=[(float(x), float(y)) for x, y in way.coords],
                tags=way.tags,
                global_junction_nodes=gj,
            )
        ]

    try:
        clipped = line.intersection(boundary_geom)
    except Exception:
        return []

    parts = _extract_linestring_geoms(clipped)
    if not parts:
        return []

    coord_to_nid: Dict[Tuple[int, int], int] = {}
    for nid, (cx, cy) in zip(way.node_ids, way.coords):
        coord_to_nid[(round(cx * 1e7), round(cy * 1e7))] = int(nid)

    out: List[ClippedRoadPart] = []
    for p_idx, part in enumerate(parts):
        if not part.is_valid or part.is_empty or len(part.coords) < 2:
            continue
        if metric_length_m(part) < min_clipped_length_m:
            continue
        p_coords = [(float(x), float(y)) for x, y in part.coords]
        p_nids = [coord_to_nid.get((round(x * 1e7), round(y * 1e7)), 0) for x, y in p_coords]
        out.append(
            ClippedRoadPart(
                osm_way_id=int(way.osm_way_id),
                part_index=p_idx,
                was_clipped=True,
                node_ids=p_nids,
                coords=p_coords,
                tags=way.tags,
                global_junction_nodes=gj,
            )
        )
    return out


def segment_clipped_road_network(
    parts: Sequence[ClippedRoadPart],
    max_segment_length_m: float = 100.0,
) -> List[SegmentedRoadRecord]:
    """
    Build local road topology across boundary-clipped way parts, identify valid
    topological intersections, split in local projected metric UTM CRS, and emit
    deterministically keyed `SegmentedRoadRecord` rows.
    """
    coord_degrees: Counter = Counter()
    node_degrees: Counter = Counter()
    for part in parts:
        seen_coords = set()
        seen_nids = set()
        for nid, (cx, cy) in zip(part.node_ids, part.coords):
            ck = (round(cx * 1e7), round(cy * 1e7))
            if ck not in seen_coords:
                coord_degrees[ck] += 1
                seen_coords.add(ck)
            if nid > 0 and nid not in seen_nids:
                node_degrees[nid] += 1
                seen_nids.add(nid)

    local_junc_coords = {ck for ck, cnt in coord_degrees.items() if cnt >= 2}
    local_junc_nids = {nid for nid, cnt in node_degrees.items() if cnt >= 2}

    output: List[SegmentedRoadRecord] = []
    for part in parts:
        if not part.was_clipped:
            way = ExtractedRoadWay(
                osm_way_id=part.osm_way_id,
                node_ids=part.node_ids,
                coords=part.coords,
                tags=part.tags,
            )
            juncs = local_junc_nids | part.global_junction_nodes
            output.extend(segment_way(way, juncs, max_segment_length_m=max_segment_length_m))
            continue

        # Split clipped part at valid topological intersections (OSM shared nodes or shared coords)
        attrs = _extract_way_attributes(part.osm_way_id, part.tags)
        if attrs is None or len(part.coords) < 2:
            continue

        split_indices = [0]
        for idx in range(1, len(part.coords) - 1):
            nid = part.node_ids[idx]
            ck = (round(part.coords[idx][0] * 1e7), round(part.coords[idx][1] * 1e7))
            if (nid > 0 and (nid in local_junc_nids or nid in part.global_junction_nodes)) or (
                ck in local_junc_coords
            ):
                split_indices.append(idx)
        split_indices.append(len(part.coords) - 1)

        for edge_ord in range(len(split_indices) - 1):
            i0, i1 = split_indices[edge_ord], split_indices[edge_ord + 1]
            sub_coords = part.coords[i0 : i1 + 1]
            sub_nids = part.node_ids[i0 : i1 + 1]
            if len(sub_coords) < 2:
                continue
            c_start, c_end = sub_coords[0], sub_coords[-1]
            s_nid, e_nid = sub_nids[0], sub_nids[-1]
            start_anchor = (
                f"n:{s_nid}:e{edge_ord}:p{part.part_index}"
                if s_nid > 0
                else f"c:{round(c_start[0]*1e7)}:{round(c_start[1]*1e7)}:e{edge_ord}:p{part.part_index}"
            )
            end_anchor = (
                f"n:{e_nid}:e{edge_ord}:p{part.part_index}"
                if e_nid > 0
                else f"c:{round(c_end[0]*1e7)}:{round(c_end[1]*1e7)}:e{edge_ord}:p{part.part_index}"
            )
            output.extend(
                _emit_edge_segments(
                    attrs=attrs,
                    edge_coords=sub_coords,
                    edge_nids=sub_nids,
                    start_anchor=start_anchor,
                    end_anchor=end_anchor,
                    max_segment_length_m=max_segment_length_m,
                )
            )
    return output
