"""
Nationwide SRAMS GIS administrative coverage, activation tier classification, and summary service.

Strictly separates:
1. Geographic availability (`admin_regions` mapped boundaries & verified LGD links across India)
2. SRAMS road intelligence activation (regions with imported local `road_segments` records)

All counts, percentages, and activation tiers are derived dynamically from persisted database
records with zero hardcoded region names. Single-pass SQL aggregation + invalidatable TTL caches
keep `/api/v1/gis/national-overview`, `/api/v1/gis/coverage`, and `/api/v1/gis/summary` fast
under concurrent browser requests while invalidating immediately on writes/imports.
"""

from collections import Counter, defaultdict
import threading
import time
from typing import Dict, List, Optional, Set, Tuple

from shapely import wkb as shapely_wkb, wkt as shapely_wkt
from shapely.geometry import mapping
from shapely.prepared import prep
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..models.gis import AdminRegion, GisSourceMapping, RoadSegment

_CACHE_LOCK = threading.Lock()
_ACTIVATION_CACHE: Dict[str, Tuple[float, Dict[str, object]]] = {}
_OVERVIEW_CACHE: Dict[str, Tuple[float, Dict[str, object]]] = {}
_COVERAGE_BASE_CACHE: Dict[str, Tuple[float, List[Dict[str, object]]]] = {}
_SUMMARY_GLOBAL_CACHE: Dict[str, Tuple[float, Dict[str, object]]] = {}
_SEARCH_INVALIDATION_VERSION = 0
_CACHE_TTL_S = 180.0


def invalidate_activation_cache() -> None:
    """Clear cached region activation, overview, coverage, and global summary after writes/imports."""
    global _SEARCH_INVALIDATION_VERSION
    with _CACHE_LOCK:
        _ACTIVATION_CACHE.clear()
        _OVERVIEW_CACHE.clear()
        _COVERAGE_BASE_CACHE.clear()
        _SUMMARY_GLOBAL_CACHE.clear()
        _SEARCH_INVALIDATION_VERSION += 1


def get_gis_cache_generation() -> int:
    with _CACHE_LOCK:
        return _SEARCH_INVALIDATION_VERSION


def _db_cache_key(session: Session) -> str:
    bind = session.get_bind()
    return f"{bind.dialect.name}:{bind.url.render_as_string(hide_password=True)}"


INTELLIGENCE_LABELS = {
    "active": "SRAMS Intelligence Active",
    "partial": "Contains Activated SRAMS Jurisdiction",
    "awaiting_activation": "Geographic Boundary Mapped (Awaiting Activation)",
    "context_only": "Geographic Context Only (Unactivated)",
}


def compute_activation_lookup(session: Session, *, use_cache: bool = True) -> Dict[str, object]:
    """
    Build fast in-memory region-level road metrics, condition breakdown, and parent propagation
    sets from active DB rows in ONE combined SQL aggregate pass.
    """
    cache_key = _db_cache_key(session)
    now = time.monotonic()
    if use_cache:
        with _CACHE_LOCK:
            cached = _ACTIVATION_CACHE.get(cache_key)
            if cached and (now - cached[0]) < _CACHE_TTL_S:
                return cached[1]

    explicit_active_ids: Set[str] = set(
        session.execute(
            select(AdminRegion.region_id).where(AdminRegion.activation_status == "active")
        ).scalars()
    )

    seg_count_by_region: Dict[str, int] = defaultdict(int)
    assessed_count_by_region: Dict[str, int] = defaultdict(int)
    seg_len_km_by_region: Dict[str, float] = defaultdict(float)
    direct_level_ids: Dict[str, Set[str]] = defaultdict(set)

    grouped_rows = session.execute(
        select(
            RoadSegment.country_region_id,
            RoadSegment.state_region_id,
            RoadSegment.district_region_id,
            RoadSegment.subdistrict_region_id,
            RoadSegment.municipality_region_id,
            RoadSegment.condition,
            RoadSegment.maintenance_priority,
            func.count(),
            func.coalesce(func.sum(RoadSegment.segment_length_m), 0.0),
            func.coalesce(func.sum(RoadSegment.report_count), 0),
        )
        .where(
            RoadSegment.active.is_(True),
            RoadSegment.network_layer == "motorable",
        )
        .group_by(
            RoadSegment.country_region_id,
            RoadSegment.state_region_id,
            RoadSegment.district_region_id,
            RoadSegment.subdistrict_region_id,
            RoadSegment.municipality_region_id,
            RoadSegment.condition,
            RoadSegment.maintenance_priority,
        )
    ).all()

    level_names = ("country", "state", "district", "subdistrict", "municipality")
    raw_len_m_by_region: Dict[str, float] = defaultdict(float)

    total_segments = 0
    total_len_m = 0.0
    green_segs = 0
    yellow_segs = 0
    red_segs = 0
    grey_segs = 0
    high_prio_segs = 0
    total_reports = 0

    for row in grouped_rows:
        cond = str(row[5] or "grey")
        prio = str(row[6] or "unassessed")
        c = int(row[7] or 0)
        lm = float(row[8] or 0.0)
        reps = int(row[9] or 0)
        if c <= 0:
            continue

        total_segments += c
        total_len_m += lm
        total_reports += reps
        is_assessed = cond in {"green", "yellow", "red"}
        if cond == "green":
            green_segs += c
        elif cond == "yellow":
            yellow_segs += c
        elif cond == "red":
            red_segs += c
        else:
            grey_segs += c
        if prio in {"high", "critical"}:
            high_prio_segs += c

        seen_in_row = set()
        for idx, level_key in enumerate(level_names):
            rid = row[idx]
            if not rid:
                continue
            rid_s = str(rid)
            direct_level_ids[level_key].add(rid_s)
            if rid_s not in seen_in_row:
                seen_in_row.add(rid_s)
                seg_count_by_region[rid_s] += c
                raw_len_m_by_region[rid_s] += lm
                if is_assessed:
                    assessed_count_by_region[rid_s] += c

    for rid_s, lm in raw_len_m_by_region.items():
        seg_len_km_by_region[rid_s] = round(lm / 1000.0, 3)

    assessed_total = green_segs + yellow_segs + red_segs
    global_roads_summary = {
        "total_segments": total_segments,
        "total_road_length_km": round(total_len_m / 1000.0, 3),
        "assessed_segments": assessed_total,
        "unverified_segments": grey_segs,
        "green_segments": green_segs,
        "yellow_segments": yellow_segs,
        "red_segments": red_segs,
        "high_priority_segments": high_prio_segs,
        "total_reports": total_reports,
    }

    result = {
        "explicit_active_ids": explicit_active_ids,
        "direct_level_ids": direct_level_ids,
        "seg_count_by_region": seg_count_by_region,
        "assessed_count_by_region": assessed_count_by_region,
        "seg_len_km_by_region": seg_len_km_by_region,
        "global_roads_summary": global_roads_summary,
    }
    if use_cache:
        with _CACHE_LOCK:
            _ACTIVATION_CACHE[cache_key] = (now, result)
            _SUMMARY_GLOBAL_CACHE[cache_key] = (now, global_roads_summary)
    return result


def get_cached_global_summary(session: Session) -> Dict[str, object]:
    """Return unfiltered national/active-network road summary reusing single-pass activation cache."""
    cache_key = _db_cache_key(session)
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _SUMMARY_GLOBAL_CACHE.get(cache_key)
        if cached and (now - cached[0]) < _CACHE_TTL_S:
            return cached[1]
    lookup = compute_activation_lookup(session, use_cache=True)
    return lookup["global_roads_summary"]


def _resolve_ancestor_names_cached(
    parent_map: Dict[str, Tuple[str, str, Optional[str]]],
    reg: AdminRegion,
) -> Tuple[str, Optional[str]]:
    country_name = "India"
    state_name: Optional[str] = None
    cur_type = reg.region_type
    cur_name = reg.name
    cur_parent = reg.parent_region_id
    for _ in range(6):
        if cur_type == "country":
            country_name = cur_name
            break
        if cur_type in {"state", "union_territory"}:
            state_name = cur_name
        if not cur_parent or cur_parent not in parent_map:
            break
        cur_name, cur_type, cur_parent = parent_map[cur_parent]
    return country_name, state_name


def get_active_coverage_entries(
    session: Session,
    *,
    use_cache: bool = True,
) -> List[Dict[str, object]]:
    """
    Return cached active SRAMS regions with pre-parsed Shapely + prepared polygons,
    GeoJSON mapping, ancestor names, and exact segment/assessed counts so pan/zoom
    `/api/v1/gis/coverage` calls avoid scanning `road_segments` or re-parsing WKT polygons.
    """
    cache_key = _db_cache_key(session)
    now = time.monotonic()
    if use_cache:
        with _CACHE_LOCK:
            cached = _COVERAGE_BASE_CACHE.get(cache_key)
            if cached and (now - cached[0]) < _CACHE_TTL_S:
                return cached[1]

    lookup = compute_activation_lookup(session, use_cache=use_cache)
    dialect_name = session.get_bind().dialect.name
    use_wkb = dialect_name == "mysql"
    geom_col = (
        func.ST_AsWKB(AdminRegion.geometry, "axis-order=long-lat")
        if use_wkb
        else AdminRegion.geometry
    )

    rows = session.execute(
        select(AdminRegion, geom_col.label("geom_payload"))
        .where(AdminRegion.activation_status == "active")
        .order_by(AdminRegion.name.asc())
    ).all()

    slug_rows = session.execute(
        select(GisSourceMapping.srams_id, GisSourceMapping.external_id).where(
            GisSourceMapping.entity_type == "admin_region",
            GisSourceMapping.source_system == "srams_region_slug",
        )
    ).all()
    slug_by_id = {str(rid): str(slug) for rid, slug in slug_rows}

    # Pre-fetch lightweight metadata map only if any active regions exist
    parent_map: Dict[str, Tuple[str, str, Optional[str]]] = {}
    if rows:
        meta_rows = session.execute(
            select(
                AdminRegion.region_id,
                AdminRegion.name,
                AdminRegion.region_type,
                AdminRegion.parent_region_id,
            ).where(AdminRegion.region_type.in_(("country", "state", "union_territory", "district", "subdistrict")))
        ).all()
        for rid, rname, rtype, pid in meta_rows:
            parent_map[str(rid)] = (str(rname), str(rtype), str(pid) if pid else None)

    entries: List[Dict[str, object]] = []
    for reg, geom_payload in rows:
        if use_wkb:
            geom = shapely_wkb.loads(
                bytes(geom_payload)
                if isinstance(geom_payload, (bytes, bytearray, memoryview))
                else geom_payload
            )
        else:
            geom = shapely_wkt.loads(geom_payload)

        rid = str(reg.region_id)
        seg_count = int(lookup["seg_count_by_region"].get(rid, 0))
        assessed_count = int(lookup["assessed_count_by_region"].get(rid, 0))
        len_km = float(lookup["seg_len_km_by_region"].get(rid, 0.0))
        country_name, state_name = _resolve_ancestor_names_cached(parent_map, reg)

        # Fallback exact count if an active region isn't cleanly indexed by its exact FK column
        if seg_count == 0 and reg.region_type not in {"municipality", "district", "state", "union_territory", "subdistrict"}:
            seg_count = int(
                session.execute(
                    select(func.count()).where(
                        RoadSegment.active.is_(True),
                        RoadSegment.network_layer == "motorable",
                        or_(
                            RoadSegment.municipality_region_id == reg.region_id,
                            RoadSegment.subdistrict_region_id == reg.region_id,
                            RoadSegment.district_region_id == reg.region_id,
                            RoadSegment.state_region_id == reg.region_id,
                        ),
                    )
                ).scalar()
                or 0
            )

        payload = {
            "region_id": rid,
            "region_slug": slug_by_id.get(rid) or str(reg.name_key),
            "region_name": reg.name,
            "region_type": reg.region_type,
            "country": country_name,
            "state": state_name,
            "coverage_status": "active",
            "road_geometry_available": seg_count > 0,
            "assessment_available": True,
            "segment_count": seg_count,
            "assessed_segments": assessed_count,
            "total_road_length_km": round(len_km, 3),
            "source": reg.source,
            "activated_at": reg.activated_at.isoformat() if reg.activated_at else None,
            "bbox": [reg.min_lon, reg.min_lat, reg.max_lon, reg.max_lat],
        }
        entries.append(
            {
                "payload": payload,
                "geometry_geojson": mapping(geom),
                "geom": geom,
                "prep_geom": prep(geom),
                "bounds": (float(reg.min_lon), float(reg.min_lat), float(reg.max_lon), float(reg.max_lat)),
            }
        )

    if use_cache:
        with _CACHE_LOCK:
            _COVERAGE_BASE_CACHE[cache_key] = (now, entries)
    return entries


def classify_region_intelligence(
    *,
    region_id: str,
    region_type: str,
    activation_status: str,
    verification_status: str,
    lgd_match_status: str,
    lookup: Dict[str, object],
) -> Dict[str, object]:
    """
    Classify an AdminRegion without conflating mapped boundaries with imported road data.
    Returns `intelligence_tier` in: `'active' | 'partial' | 'awaiting_activation' | 'context_only'`.
    """
    explicit_active_ids: Set[str] = lookup["explicit_active_ids"]
    seg_counts: Dict[str, int] = lookup["seg_count_by_region"]
    seg_lens: Dict[str, float] = lookup["seg_len_km_by_region"]

    seg_count = int(seg_counts.get(region_id, 0))
    len_km = float(seg_lens.get(region_id, 0.0))

    if activation_status == "active" or region_id in explicit_active_ids:
        tier = "active"
    elif seg_count > 0:
        if region_type in {"municipality"}:
            tier = "active"
        else:
            tier = "partial"
    elif verification_status == "verified" or lgd_match_status == "verified":
        tier = "awaiting_activation"
    else:
        tier = "context_only"

    return {
        "intelligence_tier": tier,
        "intelligence_label": INTELLIGENCE_LABELS[tier],
        "has_active_roads": seg_count > 0,
        "active_segment_count": seg_count,
        "active_road_length_km": round(len_km, 3),
    }


def build_national_overview(session: Session, *, use_cache: bool = True) -> Dict[str, object]:
    """
    Aggregate pan-India administrative hierarchy metrics and SRAMS intelligence coverage
    strictly from persisted `admin_regions` and active `road_segments`, reusing single-pass
    SQL aggregation + short-TTL invalidatable caching.
    """
    cache_key = _db_cache_key(session)
    now = time.monotonic()
    if use_cache:
        with _CACHE_LOCK:
            cached = _OVERVIEW_CACHE.get(cache_key)
            if cached and (now - cached[0]) < _CACHE_TTL_S:
                return cached[1]

    lookup = compute_activation_lookup(session, use_cache=use_cache)
    roads_summary = lookup["global_roads_summary"]

    region_rows = session.execute(
        select(
            AdminRegion.region_id,
            AdminRegion.name,
            AdminRegion.region_type,
            AdminRegion.parent_region_id,
            AdminRegion.lgd_code,
            AdminRegion.lgd_match_status,
            AdminRegion.verification_status,
            AdminRegion.activation_status,
            AdminRegion.min_lon,
            AdminRegion.min_lat,
            AdminRegion.max_lon,
            AdminRegion.max_lat,
        )
    ).all()

    type_counts: Counter = Counter()
    district_count_by_state: Counter = Counter()
    verified_boundaries = 0
    lgd_matched = 0
    active_by_type: Counter = Counter()

    states_summary: List[Dict[str, object]] = []
    active_regions: List[Dict[str, object]] = []

    for r in region_rows:
        rid = str(r.region_id)
        rtype = str(r.region_type)
        type_counts[rtype] += 1
        if r.verification_status == "verified":
            verified_boundaries += 1
        if r.lgd_match_status == "verified":
            lgd_matched += 1

        intel = classify_region_intelligence(
            region_id=rid,
            region_type=rtype,
            activation_status=r.activation_status,
            verification_status=r.verification_status,
            lgd_match_status=r.lgd_match_status,
            lookup=lookup,
        )
        if intel["intelligence_tier"] == "active":
            active_by_type[rtype] += 1

        if rtype == "district" and r.parent_region_id:
            district_count_by_state[str(r.parent_region_id)] += 1

        if r.activation_status == "active" or rid in lookup["explicit_active_ids"]:
            active_regions.append(
                {
                    "region_id": rid,
                    "name": r.name,
                    "region_type": rtype,
                    "active_segment_count": int(lookup["seg_count_by_region"].get(rid, 0)),
                    "active_road_length_km": float(lookup["seg_len_km_by_region"].get(rid, 0.0)),
                    "bbox": [r.min_lon, r.min_lat, r.max_lon, r.max_lat],
                }
            )

        if rtype in {"state", "union_territory"}:
            states_summary.append(
                {
                    "region_id": rid,
                    "name": r.name,
                    "region_type": rtype,
                    "lgd_code": r.lgd_code,
                    "lgd_match_status": r.lgd_match_status,
                    "verification_status": r.verification_status,
                    "activation_status": r.activation_status,
                    "intelligence_tier": intel["intelligence_tier"],
                    "intelligence_label": intel["intelligence_label"],
                    "has_active_roads": intel["has_active_roads"],
                    "active_segment_count": intel["active_segment_count"],
                    "active_road_length_km": intel["active_road_length_km"],
                    "district_count": 0,  # populated below once full district counts finish
                    "bbox": [r.min_lon, r.min_lat, r.max_lon, r.max_lat],
                }
            )

    for st in states_summary:
        st["district_count"] = int(district_count_by_state.get(st["region_id"], 0))
    states_summary.sort(key=lambda item: (0 if item["has_active_roads"] else 1, item["name"]))
    active_regions.sort(key=lambda item: item["name"])

    total_states = int(type_counts.get("state", 0))
    total_uts = int(type_counts.get("union_territory", 0))
    total_states_uts = total_states + total_uts
    total_districts = int(type_counts.get("district", 0))
    total_subdistricts = int(type_counts.get("subdistrict", 0))
    total_municipalities = int(type_counts.get("municipality", 0))
    total_regions = len(region_rows)

    activated_regions_total = int(sum(active_by_type.values()))
    activated_municipalities = int(active_by_type.get("municipality", 0))
    awaiting_activation_regions = max(0, total_regions - activated_regions_total)
    awaiting_municipalities = max(0, total_municipalities - activated_municipalities)

    states_with_roads = len(lookup["direct_level_ids"].get("state", set()))
    districts_with_roads = len(lookup["direct_level_ids"].get("district", set()))

    official_states_uts_denom = 36
    geo_states_pct = round(min(100.0, (total_states_uts / official_states_uts_denom) * 100.0), 2)
    geo_verified_regions_pct = (
        round((verified_boundaries / total_regions) * 100.0, 2) if total_regions else 0.0
    )
    intel_muni_pct = (
        round((activated_municipalities / total_municipalities) * 100.0, 2)
        if total_municipalities
        else 0.0
    )
    intel_states_pct = (
        round((states_with_roads / total_states_uts) * 100.0, 2) if total_states_uts else 0.0
    )

    overview = {
        "hierarchy": {
            "countries": int(type_counts.get("country", 0)),
            "states": total_states,
            "union_territories": total_uts,
            "states_and_union_territories": total_states_uts,
            "districts": total_districts,
            "subdistricts": total_subdistricts,
            "municipalities": total_municipalities,
            "total_regions": total_regions,
            "verified_boundary_regions": verified_boundaries,
            "lgd_verified_regions": lgd_matched,
        },
        "coverage": {
            "activated_regions_count": activated_regions_total,
            "awaiting_activation_regions_count": awaiting_activation_regions,
            "activated_municipalities_count": activated_municipalities,
            "awaiting_activation_municipalities_count": awaiting_municipalities,
            "states_with_active_intelligence": states_with_roads,
            "districts_with_active_intelligence": districts_with_roads,
            "geographic_availability_states_pct": geo_states_pct,
            "geographic_availability_states_denominator": official_states_uts_denom,
            "geographic_verified_boundaries_pct": geo_verified_regions_pct,
            "geographic_verified_boundaries_denominator": total_regions,
            "intelligence_coverage_municipalities_pct": intel_muni_pct,
            "intelligence_coverage_municipalities_denominator": total_municipalities,
            "intelligence_coverage_states_pct": intel_states_pct,
            "intelligence_coverage_states_denominator": total_states_uts,
        },
        "roads": {
            "total_imported_segments": roads_summary["total_segments"],
            "total_monitored_length_km": roads_summary["total_road_length_km"],
            "assessed_segments": roads_summary["assessed_segments"],
            "unverified_segments": roads_summary["unverified_segments"],
            "green_segments": roads_summary["green_segments"],
            "yellow_segments": roads_summary["yellow_segments"],
            "red_segments": roads_summary["red_segments"],
            "total_reports": roads_summary["total_reports"],
        },
        "active_regions": active_regions,
        "states_summary": states_summary,
    }
    if use_cache:
        with _CACHE_LOCK:
            _OVERVIEW_CACHE[cache_key] = (now, overview)
    return overview
