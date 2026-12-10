"""
Administrative boundary extraction, polygon assembly, hierarchy construction, and
verified LGD cross-referencing (never invents LGD codes or fakes missing boundaries).

Follows OpenStreetMap India boundary conventions:
- admin_level 2: Country (India)
- admin_level 4: States (28) and Union Territories (8)
- admin_level 5: Districts (~760)
- admin_level 6 / 7: Subdistricts / Tehsils / Talukas / Mandals / Blocks
- admin_level 8: Municipalities / Cities / Towns
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from shapely.geometry import LineString, MultiPolygon, Polygon, box
from shapely.ops import linemerge, polygonize, unary_union
from shapely.validation import make_valid

from .geometry_utils import line_bbox
from .pbf_reader import OsmRelationRecord

ADMIN_LEVEL_TO_REGION_TYPE = {
    2: "country",
    4: "state",  # updated to "union_territory" for the 8 Indian Union Territories
    5: "district",
    6: "subdistrict",
    7: "subdistrict",
    8: "municipality",
}

KNOWN_UNION_TERRITORIES = frozenset(
    {
        "andamanandnicobarislands",
        "chandigarh",
        "dadraandnagarhavelianddamananddiu",
        "delhi",
        "nctofdelhi",
        "jammuandkashmir",
        "ladakh",
        "lakshadweep",
        "puducherry",
    }
)


def normalize_region_key(name: str) -> str:
    folded = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"^\s*the\s+", "", folded, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b(district|state|union territory|division)\b", "", cleaned, flags=re.IGNORECASE)
    return re.sub(r"[^a-z0-9]+", "", cleaned.lower())


@dataclass
class AssembledAdminRegion:
    osm_relation_id: int
    name: str
    name_key: str
    region_type: str
    admin_level: int
    wkt_geometry: str
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float
    iso_code: Optional[str] = None
    parent_osm_relation_id: Optional[int] = None
    lgd_code: Optional[str] = None
    lgd_match_status: str = "unmatched"
    verification_status: str = "pending"


def _classify_region_type(admin_level: int, name: str, tags: Dict[str, str]) -> Optional[str]:
    base = ADMIN_LEVEL_TO_REGION_TYPE.get(admin_level)
    if not base:
        return None
    if admin_level == 4:
        key = normalize_region_key(name)
        iso = str(tags.get("ISO3166-2", "")).strip().upper()
        border_type = tags.get("border_type", "").lower()
        if (
            key in KNOWN_UNION_TERRITORIES
            or iso in {"IN-AN", "IN-CH", "IN-DH", "IN-DL", "IN-JK", "IN-LA", "IN-LD", "IN-PY"}
            or "union_territory" in border_type
        ):
            return "union_territory"
        return "state"
    return base


def _safe_polygonize(lines: List[LineString], max_clip_gap_deg: float = 0.08):
    """
    Assemble closed rings from outer/inner lines. If a single Geofabrik-clipped
    outer line has a tiny endpoint gap (< max_clip_gap_deg), close it and return
    `(geometry, True)` so caller marks it `clipped_border_closed`.
    """
    if not lines:
        return None, False

    polys = list(polygonize(lines))
    clipped_closed = False

    # Recover extract-clipped rings (e.g., 1 missing border way on India / Arunachal Pradesh)
    merged_lines = linemerge(lines)
    candidates = (
        list(getattr(merged_lines, "geoms", []))
        if merged_lines.geom_type == "MultiLineString"
        else ([merged_lines] if merged_lines.geom_type == "LineString" else [])
    )
    extra_closed = []
    for line in candidates:
        if line.is_ring or len(line.coords) < 3:
            continue
        p0, p1 = line.coords[0], line.coords[-1]
        if abs(p0[0] - p1[0]) <= max_clip_gap_deg and abs(p0[1] - p1[1]) <= max_clip_gap_deg:
            closed_coords = list(line.coords) + [p0]
            try:
                poly = Polygon(closed_coords)
                if not poly.is_valid:
                    poly = make_valid(poly)
                if poly and not poly.is_empty:
                    extra_closed.append(poly)
                    clipped_closed = True
            except Exception:
                continue

    all_polys = polys + extra_closed
    if not all_polys:
        return None, False

    merged = unary_union(all_polys)
    if not merged.is_valid:
        merged = make_valid(merged)
    if merged.is_empty:
        return None, False
    if isinstance(merged, (Polygon, MultiPolygon)):
        return merged, clipped_closed

    poly_parts = [g for g in getattr(merged, "geoms", []) if isinstance(g, (Polygon, MultiPolygon))]
    if not poly_parts:
        return None, False
    return unary_union(poly_parts), clipped_closed


def assemble_boundary_relation(
    relation: OsmRelationRecord,
    way_coords_lookup: Dict[int, List[Tuple[float, float]]],
    india_only: bool = True,
) -> Tuple[Optional[AssembledAdminRegion], Optional[str]]:
    """
    Reassemble an OSM `boundary=administrative` relation into a valid polygon geometry.
    Returns `(AssembledAdminRegion, None)` or `(None, reason)`.
    """
    tags = relation.tags
    if tags.get("boundary") != "administrative":
        return None, "not_administrative"

    try:
        admin_level = int(str(tags.get("admin_level", "")).strip())
    except (ValueError, TypeError):
        return None, "missing_admin_level"

    if admin_level not in ADMIN_LEVEL_TO_REGION_TYPE:
        return None, "unsupported_admin_level"

    raw_name = tags.get("name:en") or tags.get("name") or ""
    name = str(raw_name).strip()[:200]
    if not name:
        return None, "missing_name"

    iso_code = str(tags.get("ISO3166-2", "")).strip().upper() or None
    if india_only:
        if admin_level == 2 and relation.osm_relation_id != 304716 and normalize_region_key(name) != "india":
            return None, "non_india_country"
        if admin_level == 4 and iso_code and not iso_code.startswith("IN-"):
            return None, "non_india_state_or_province"

    region_type = _classify_region_type(admin_level, name, tags)
    if not region_type:
        return None, "unsupported_type"

    outer_lines: List[LineString] = []
    inner_lines: List[LineString] = []
    for member in relation.members:
        if member.member_type != "way":
            continue
        coords = way_coords_lookup.get(member.ref_id)
        if not coords or len(coords) < 2:
            continue
        try:
            line = LineString(coords)
        except Exception:
            continue
        if member.role == "inner":
            inner_lines.append(line)
        else:
            outer_lines.append(line)

    outer_geom, clipped_closed = _safe_polygonize(outer_lines)
    if outer_geom is None or outer_geom.is_empty:
        return None, "incomplete_or_invalid_outer_rings"

    if inner_lines:
        inner_geom, _ = _safe_polygonize(inner_lines)
        if inner_geom is not None and not inner_geom.is_empty:
            try:
                outer_geom = outer_geom.difference(inner_geom)
                if not outer_geom.is_valid:
                    outer_geom = make_valid(outer_geom)
            except Exception:
                pass

    if outer_geom is None or outer_geom.is_empty or not outer_geom.is_valid:
        return None, "invalid_boundary_geometry"

    min_lon, min_lat, max_lon, max_lat = line_bbox(outer_geom)
    return (
        AssembledAdminRegion(
            osm_relation_id=int(relation.osm_relation_id),
            name=name,
            name_key=normalize_region_key(name),
            region_type=region_type,
            admin_level=admin_level,
            wkt_geometry=outer_geom.wkt,
            min_lon=min_lon,
            min_lat=min_lat,
            max_lon=max_lon,
            max_lat=max_lat,
            iso_code=iso_code,
            verification_status="clipped_border_closed" if clipped_closed else "pending",
        ),
        None,
    )


def build_containment_hierarchy(
    regions: List[AssembledAdminRegion],
    geoms_by_rel_id: Dict[int, object],
    prune_outside_india: bool = True,
) -> Tuple[List[AssembledAdminRegion], int]:
    """
    Assign `parent_osm_relation_id` strictly checking point containment before area overlap.
    When `prune_outside_india=True` and Indian states exist, drop non-India border sub-regions
    (levels 5..8) that fall outside every accepted Indian State/UT.
    """
    by_level: Dict[int, List[AssembledAdminRegion]] = {}
    for reg in regions:
        by_level.setdefault(reg.admin_level, []).append(reg)

    india_country = next(
        (r for r in by_level.get(2, []) if r.osm_relation_id == 304716 or r.name_key == "india"),
        None,
    )
    india_state_ids = {r.osm_relation_id for r in by_level.get(4, [])}

    parent_search_order = {
        4: [2],
        5: [4],
        6: [5, 4],
        7: [6, 5, 4],
        8: [6, 5, 4],
    }

    for reg in regions:
        if reg.admin_level == 4 and india_country is not None:
            # All IN-* states/UTs belong directly under India
            if reg.iso_code and reg.iso_code.startswith("IN-"):
                reg.parent_osm_relation_id = india_country.osm_relation_id
                continue

        candidate_levels = parent_search_order.get(reg.admin_level, [])
        child_geom = geoms_by_rel_id.get(reg.osm_relation_id)
        if child_geom is None:
            continue
        rep_point = child_geom.representative_point()

        assigned_parent: Optional[int] = None
        for plevel in candidate_levels:
            candidates = by_level.get(plevel, [])
            contained_match: Optional[int] = None
            best_area = 0.0
            overlap_match: Optional[int] = None

            for cand in candidates:
                if (
                    rep_point.x < cand.min_lon
                    or rep_point.x > cand.max_lon
                    or rep_point.y < cand.min_lat
                    or rep_point.y > cand.max_lat
                ):
                    continue
                p_geom = geoms_by_rel_id.get(cand.osm_relation_id)
                if p_geom is None:
                    continue
                try:
                    if p_geom.contains(rep_point):
                        contained_match = cand.osm_relation_id
                        break
                    inter = p_geom.intersection(box(reg.min_lon, reg.min_lat, reg.max_lon, reg.max_lat))
                    if inter.area > best_area:
                        best_area = inter.area
                        overlap_match = cand.osm_relation_id
                except Exception:
                    continue

            assigned_parent = contained_match or (overlap_match if best_area > 0.0 else None)
            if assigned_parent is not None:
                break
        reg.parent_osm_relation_id = assigned_parent

    if not prune_outside_india or not india_state_ids:
        return regions, 0

    accepted: List[AssembledAdminRegion] = []
    pruned = 0
    accepted_ids = set(india_state_ids)
    if india_country is not None:
        accepted_ids.add(india_country.osm_relation_id)

    for reg in sorted(regions, key=lambda r: r.admin_level):
        if reg.admin_level in (2, 4):
            accepted.append(reg)
        elif reg.parent_osm_relation_id in accepted_ids:
            accepted.append(reg)
            accepted_ids.add(reg.osm_relation_id)
        else:
            pruned += 1
    return accepted, pruned


def match_verified_lgd_codes(regions: List[AssembledAdminRegion], directory_service) -> None:
    """
    Attach official LGD codes ONLY when verified by exact normalized name match
    against `LocationDirectoryService`. Skips fallback records and never invents IDs.
    """
    if directory_service is None:
        return

    try:
        states_res = directory_service.get_states()
    except Exception:
        return

    if not states_res or states_res.get("meta", {}).get("source") == "fallback":
        return

    lgd_states = {normalize_region_key(s["name"]): str(s["code"]) for s in states_res.get("items", [])}
    rel_to_state_lgd: Dict[int, str] = {}

    for reg in regions:
        if reg.region_type in {"state", "union_territory"}:
            code = lgd_states.get(reg.name_key)
            if code:
                reg.lgd_code = code
                reg.lgd_match_status = "verified"
                if reg.verification_status == "pending":
                    reg.verification_status = "verified"
                rel_to_state_lgd[reg.osm_relation_id] = code

    districts_cache: Dict[str, Dict[str, str]] = {}
    for reg in regions:
        if reg.region_type == "district" and reg.parent_osm_relation_id:
            parent_lgd = rel_to_state_lgd.get(reg.parent_osm_relation_id)
            if not parent_lgd:
                continue
            if parent_lgd not in districts_cache:
                try:
                    dist_res = directory_service.get_districts(parent_lgd)
                except Exception:
                    districts_cache[parent_lgd] = {}
                    continue
                if not dist_res or dist_res.get("meta", {}).get("source") == "fallback":
                    districts_cache[parent_lgd] = {}
                else:
                    districts_cache[parent_lgd] = {
                        normalize_region_key(d["name"]): str(d["code"])
                        for d in dist_res.get("items", [])
                    }
            dist_code = districts_cache[parent_lgd].get(reg.name_key)
            if dist_code:
                reg.lgd_code = dist_code
                reg.lgd_match_status = "verified"
                if reg.verification_status == "pending":
                    reg.verification_status = "verified"
