"""
Intelligent, database-backed SRAMS GIS road search & corridor grouping service.

Features:
- Two-stage indexed query plan: filters compact `road_way_metadata` (~5.6k rows) first,
  then pulls `road_segments` via `ix_road_segments_primary_way` without scanning 132k rows
  with leading-wildcard LIKE/LOWER OUTER JOINs (with automatic fallback for un-enriched test DBs).
- Normalizes highway references (`NH 48` <-> `NH48` <-> `NH-48`), dashes, abbreviations,
  and multilingual/alias OSM metadata (`alt_name`, `name:mr`, `official_name`, `ref:old`, `int_ref`).
- Groups split segments into unified road corridors (and detects disconnected spatial portions)
  while preserving backwards-compatible `segment_id`, `bbox`, and `center` fields.
"""

from collections import Counter, OrderedDict, defaultdict
import re
import threading
import time
from typing import Dict, List, Optional, Tuple

from sqlalchemy import and_, inspect as sa_inspect, or_, select, text
from sqlalchemy.orm import Session

from ..models.gis import AdminRegion, RoadSegment, RoadWayMetadata
from .constants import ROAD_IMPORTANCE_WEIGHTS, VALID_CONDITIONS
from .geometry_utils import haversine_distance_m
from .national_overview import get_gis_cache_generation
from .search_normalizer import collapse_alnum, expand_ref_tokens, normalize_text, parse_query_intent

MAX_CANDIDATE_ROWS = 2500
PORTION_GAP_THRESHOLD_M = 1500.0
_PRIORITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "unassessed": 0}
_CONDITION_SEVERITY = {"red": 4, "yellow": 3, "green": 2, "grey": 1}
_REGION_TYPE_RANK = {
    "municipality": 0,
    "district": 1,
    "union_territory": 2,
    "state": 3,
    "subdistrict": 4,
    "country": 5,
}
_LOCATION_NAME_ALIASES: Dict[str, Tuple[str, ...]] = {
    "bengaluru": ("bengaluru", "bangalore"),
    "bangalore": ("bangalore", "bengaluru"),
    "mumbai": ("mumbai", "bombay"),
    "bombay": ("bombay", "mumbai"),
    "pune": ("pune", "poona"),
    "poona": ("poona", "pune"),
    "mysuru": ("mysuru", "mysore"),
    "mysore": ("mysore", "mysuru"),
    "kolkata": ("kolkata", "calcutta"),
    "calcutta": ("calcutta", "kolkata"),
    "chennai": ("chennai", "madras"),
    "madras": ("madras", "chennai"),
    "gurugram": ("gurugram", "gurgaon"),
    "gurgaon": ("gurgaon", "gurugram"),
    "prayagraj": ("prayagraj", "allahabad"),
    "allahabad": ("allahabad", "prayagraj"),
    "vadodara": ("vadodara", "baroda"),
    "baroda": ("baroda", "vadodara"),
    "newdelhi": ("new delhi", "delhi"),
    "delhi": ("delhi", "new delhi"),
}

_SEARCH_LOCK = threading.Lock()
_HAS_META_CACHE: Dict[str, bool] = {}
_ALL_ENRICHED_CACHE: Dict[str, Tuple[int, bool]] = {}
_SEARCH_RESULT_CACHE: "OrderedDict[Tuple, Tuple[float, Dict[str, object]]]" = OrderedDict()
_SEARCH_CACHE_TTL_S = 30.0
_SEARCH_CACHE_MAX = 256


def _cache_get(cache_key: Tuple, now_t: float) -> Optional[Dict[str, object]]:
    with _SEARCH_LOCK:
        hit = _SEARCH_RESULT_CACHE.get(cache_key)
        if hit and (now_t - hit[0]) < _SEARCH_CACHE_TTL_S:
            _SEARCH_RESULT_CACHE.move_to_end(cache_key)
            return dict(hit[1])
        if hit:
            _SEARCH_RESULT_CACHE.pop(cache_key, None)
    return None


def _cache_put(cache_key: Tuple, now_t: float, value: Dict[str, object]) -> None:
    with _SEARCH_LOCK:
        if cache_key in _SEARCH_RESULT_CACHE:
            _SEARCH_RESULT_CACHE.move_to_end(cache_key)
        _SEARCH_RESULT_CACHE[cache_key] = (now_t, value)
        while len(_SEARCH_RESULT_CACHE) > _SEARCH_CACHE_MAX:
            _SEARCH_RESULT_CACHE.popitem(last=False)


def warm_search_metadata_cache(session: Session) -> bool:
    """Prewarm search metadata table and enrichment completeness check once at startup."""
    db_key = _db_key(session)
    if not _has_metadata_table(session, db_key):
        return False
    return _all_named_ways_enriched(session, db_key, get_gis_cache_generation())


def invalidate_search_cache() -> None:
    """Clear search result & metadata schema/enrichment caches after imports or updates."""
    with _SEARCH_LOCK:
        _SEARCH_RESULT_CACHE.clear()
        _ALL_ENRICHED_CACHE.clear()
        _HAS_META_CACHE.clear()


def _db_key(session: Session) -> str:
    bind = session.get_bind()
    return f"{bind.dialect.name}:{bind.url.render_as_string(hide_password=True)}"


def _has_metadata_table(session: Session, db_key: str) -> bool:
    with _SEARCH_LOCK:
        cached = _HAS_META_CACHE.get(db_key)
    if cached is not None:
        return cached
    exists = bool(sa_inspect(session.get_bind()).has_table("road_way_metadata"))
    with _SEARCH_LOCK:
        _HAS_META_CACHE[db_key] = exists
    return exists


def _all_named_ways_enriched(session: Session, db_key: str, cache_gen: int) -> bool:
    """Return True when every active named/ref segment has a matching `road_way_metadata` row."""
    with _SEARCH_LOCK:
        cached = _ALL_ENRICHED_CACHE.get(db_key)
        if cached and cached[0] == cache_gen:
            return cached[1]
    row = session.execute(
        text(
            "SELECT 1 FROM road_segments r LEFT JOIN road_way_metadata m "
            "ON r.primary_osm_way_id = m.osm_way_id "
            "WHERE r.active = 1 AND (r.road_name IS NOT NULL OR r.road_ref IS NOT NULL) "
            "AND m.osm_way_id IS NULL LIMIT 1"
        )
    ).first()
    is_complete = row is None
    with _SEARCH_LOCK:
        _ALL_ENRICHED_CACHE[db_key] = (cache_gen, is_complete)
    return is_complete


def _pattern_match(column, pattern: str, dialect_name: str):
    # On MySQL utf8mb4_unicode_ci / utf8mb4_0900_ai_ci is already case-insensitive;
    # avoiding LOWER(col) lets MySQL skip per-row lowercasing overhead.
    return column.like(pattern) if dialect_name == "mysql" else column.ilike(pattern)


def _expand_location_terms(term: str) -> List[str]:
    norm = re.sub(r"\s+", " ", str(term or "").strip()).lower()
    if not norm:
        return []
    key = collapse_alnum(norm).lower()
    variants = [norm]
    for cand in _LOCATION_NAME_ALIASES.get(key, ()):
        if cand not in variants:
            variants.append(cand)
    return variants


def _query_matching_admin_regions(session: Session, raw_term: str, dialect_name: str):
    variants = _expand_location_terms(raw_term)
    if not variants:
        return []
    ors = []
    for var in variants:
        key = collapse_alnum(var).lower()
        if key:
            ors.append(AdminRegion.name_key == key)
            ors.append(AdminRegion.name_key.like(f"{key}%"))
        ors.append(_pattern_match(AdminRegion.name, f"{var}%", dialect_name))
        ors.append(_pattern_match(AdminRegion.name, f"% {var}%", dialect_name))
    return (
        session.execute(
            select(
                AdminRegion.region_id,
                AdminRegion.name,
                AdminRegion.name_key,
                AdminRegion.region_type,
                AdminRegion.parent_region_id,
                AdminRegion.activation_status,
            ).where(or_(*ors))
        )
        .all()
    )


def _region_has_imported_roads(
    session: Session, region_ids: List[str], region_types: Optional[List[str]] = None
) -> bool:
    if not region_ids:
        return False
    dialect_name = session.get_bind().dialect.name
    for col in (
        RoadSegment.municipality_region_id,
        RoadSegment.district_region_id,
        RoadSegment.state_region_id,
    ):
        if (
            session.execute(
                select(RoadSegment.segment_id)
                .where(RoadSegment.active.is_(True), col.in_(region_ids))
                .limit(1)
            ).first()
            is not None
        ):
            return True

    types_set = set(region_types or ())
    has_indexed_level = bool(types_set & {"municipality", "district", "state", "union_territory"})
    if dialect_name != "mysql" or not has_indexed_level:
        for col in (RoadSegment.subdistrict_region_id, RoadSegment.country_region_id):
            if (
                session.execute(
                    select(RoadSegment.segment_id)
                    .where(RoadSegment.active.is_(True), col.in_(region_ids))
                    .limit(1)
                ).first()
                is not None
            ):
                return True
    return False


def _resolve_location_query(session: Session, location_query: str, dialect_name: str) -> Dict[str, object]:
    """
    Resolve explicit city/district/state text (e.g. 'Bengaluru', 'Delhi', 'Pune', 'Karnataka')
    dynamically against the existing `admin_regions` hierarchy.
    """
    parts = [p.strip() for p in str(location_query or "").split(",") if p.strip()]
    if not parts:
        return {"query": location_query, "matched": False, "region_ids": []}

    primary_matches = _query_matching_admin_regions(session, parts[0], dialect_name)
    if not primary_matches:
        return {
            "query": location_query,
            "matched": False,
            "region_id": None,
            "region_name": None,
            "region_type": None,
            "activation_status": None,
            "region_ids": [],
            "has_imported_roads": False,
        }

    # Narrow multi-part location queries like "Deccan, Pune" or "Bengaluru, Karnataka" if parent matches exist
    if len(parts) > 1:
        parent_matches = _query_matching_admin_regions(session, parts[-1], dialect_name)
        parent_ids = {r.region_id for r in parent_matches}
        if parent_ids:
            narrowed = [r for r in primary_matches if r.parent_region_id in parent_ids]
            if narrowed:
                primary_matches = narrowed

    primary_variants = _expand_location_terms(parts[0])
    primary_keys = {collapse_alnum(v).lower() for v in primary_variants}

    def _sort_key(r):
        is_exact = 0 if (r.name_key in primary_keys or str(r.name).strip().lower() in primary_variants) else 1
        is_active = 0 if r.activation_status == "active" else 1
        type_rank = _REGION_TYPE_RANK.get(r.region_type, 9)
        return (is_exact, is_active, type_rank, str(r.name))

    sorted_matches = sorted(primary_matches, key=_sort_key)
    rep = sorted_matches[0]
    region_ids = [r.region_id for r in sorted_matches]
    region_types = [r.region_type for r in sorted_matches]
    return {
        "query": location_query,
        "matched": True,
        "region_id": rep.region_id,
        "region_name": rep.name,
        "region_type": rep.region_type,
        "activation_status": rep.activation_status,
        "region_ids": region_ids,
        "has_imported_roads": _region_has_imported_roads(session, region_ids, region_types),
    }


def _describe_explicit_region_filters(
    session: Session,
    *,
    state_id: str,
    district_id: str,
    region_id: str,
) -> Optional[Dict[str, object]]:
    target_id = region_id or district_id or state_id
    if not target_id:
        return None
    row = session.execute(
        select(
            AdminRegion.region_id,
            AdminRegion.name,
            AdminRegion.region_type,
            AdminRegion.activation_status,
        ).where(AdminRegion.region_id == target_id)
    ).first()
    if row is None:
        return {
            "query": target_id,
            "matched": False,
            "region_id": target_id,
            "region_name": None,
            "region_type": None,
            "activation_status": None,
            "region_ids": [target_id],
            "has_imported_roads": False,
        }
    return {
        "query": row.name,
        "matched": True,
        "region_id": row.region_id,
        "region_name": row.name,
        "region_type": row.region_type,
        "activation_status": row.activation_status,
        "region_ids": [row.region_id],
        "has_imported_roads": _region_has_imported_roads(session, [row.region_id], [row.region_type]),
    }


def _score_row_match(row, meta: Optional[RoadWayMetadata], intent: Dict[str, object]) -> Tuple[int, List[str]]:
    raw_q = str(intent.get("road_query") or intent["raw"]).strip()
    norm_q = str(intent["norm"])
    compact_q = str(intent["compact"])
    is_ref_q = bool(intent["is_ref_query"])
    ref_vars = list(intent["ref_variants"])
    name_vars = list(intent["name_variants"])
    tokens = list(intent["tokens"])

    matched_via: List[str] = []
    score = 0

    if raw_q and row.segment_id == raw_q:
        return 1000, ["segment_id"]
    if raw_q.isdigit() and len(raw_q) >= 5 and int(raw_q) == int(row.primary_osm_way_id):
        return 950, ["osm_way_id"]

    seg_ref = str(row.road_ref or "").strip()
    meta_raw_ref = str(meta.raw_ref or "").strip() if meta else ""
    meta_ref_old = str(meta.ref_old or "").strip() if meta else ""
    meta_int_ref = str(meta.int_ref or "").strip() if meta else ""
    ref_tokens_upper = expand_ref_tokens(seg_ref or meta_raw_ref, meta_ref_old, meta_int_ref)
    ref_tokens_compact = {collapse_alnum(tok) for tok in ref_tokens_upper}

    if compact_q and compact_q in ref_tokens_compact:
        primary_tokens = {collapse_alnum(t) for t in expand_ref_tokens(seg_ref or meta_raw_ref)}
        if compact_q in primary_tokens:
            score = max(score, 260)
            matched_via.append(f"ref:{seg_ref or meta_raw_ref}")
        else:
            score = max(score, 210)
            matched_via.append(f"ref_alt:{meta_ref_old or meta_int_ref}")
    elif is_ref_q:
        for rv in ref_vars:
            rc = rv.replace(" ", "").replace("-", "")
            pat = re.compile(rf"(?<![0-9]){re.escape(rc)}(?![0-9])", re.IGNORECASE)
            if any(pat.search(rt) for rt in ref_tokens_compact):
                score = max(score, 140)
                matched_via.append(f"ref_variant:{seg_ref or meta_raw_ref or meta_ref_old}")
                break

    name_fields = [
        ("road_name", row.road_name, 220),
        ("name_en", meta.name_en if meta else None, 205),
        ("alt_name", meta.alt_name if meta else None, 200),
        ("official_name", meta.official_name if meta else None, 195),
        ("short_name", meta.short_name if meta else None, 190),
        ("loc_name", meta.loc_name if meta else None, 185),
        ("old_name", meta.old_name if meta else None, 175),
        ("name_mr", meta.name_mr if meta else None, 180),
        ("alt_name_mr", meta.alt_name_mr if meta else None, 175),
    ]
    for field_label, field_val, weight in name_fields:
        if not field_val:
            continue
        raw_val = str(field_val).strip()
        norm_val = normalize_text(raw_val)
        val_lower = raw_val.lower()
        if norm_q and (norm_val == norm_q or val_lower == raw_q.lower()):
            score = max(score, weight + 30)
            matched_via.append(f"{field_label}:{raw_val}")
        elif any(nv == norm_val for nv in name_vars):
            score = max(score, weight + 15)
            matched_via.append(f"{field_label}:{raw_val}")
        elif norm_q and norm_val.startswith(norm_q):
            score = max(score, weight)
            matched_via.append(f"{field_label}:{raw_val}")
        elif any(nv in norm_val or nv in val_lower for nv in name_vars):
            score = max(score, weight - 30)
            matched_via.append(f"{field_label}:{raw_val}")
        elif tokens and all(tok in norm_val for tok in tokens):
            score = max(score, weight - 55)
            matched_via.append(f"{field_label}:{raw_val}")

    hw_boost = int(round(ROAD_IMPORTANCE_WEIGHTS.get(row.highway, 0.25) * 20))
    return score + hw_boost, matched_via


def _cluster_portions(segments: List[dict]) -> List[Dict[str, object]]:
    """Identify disconnected spatial portions (> 1.5 km apart) within a corridor."""
    if not segments:
        return []
    ordered = sorted(segments, key=lambda s: (s["center"][0], s["center"][1]))
    clusters: List[List[dict]] = [[ordered[0]]]
    for seg in ordered[1:]:
        prev = clusters[-1][-1]
        gap_m = haversine_distance_m(
            prev["center"][0], prev["center"][1], seg["center"][0], seg["center"][1]
        )
        if gap_m > PORTION_GAP_THRESHOLD_M:
            clusters.append([seg])
        else:
            clusters[-1].append(seg)

    portions: List[Dict[str, object]] = []
    for cl in clusters:
        min_lon = min(s["bbox"][0] for s in cl)
        min_lat = min(s["bbox"][1] for s in cl)
        max_lon = max(s["bbox"][2] for s in cl)
        max_lat = max(s["bbox"][3] for s in cl)
        portions.append(
            {
                "bbox": [min_lon, min_lat, max_lon, max_lat],
                "center": [round((min_lon + max_lon) / 2.0, 6), round((min_lat + max_lat) / 2.0, 6)],
                "segment_count": len(cl),
                "segment_ids": [s["segment_id"] for s in cl[:100]],
            }
        )
    return portions


def _format_empty_search_response(
    *,
    limit: int,
    offset: int,
    group_by: str,
    search_scope: str,
    location_context: Optional[Dict[str, object]],
    gps_ranking_applied: bool,
    gps_overridden_by_explicit_location: bool,
) -> Dict[str, object]:
    if location_context and location_context.get("matched") and not location_context.get("has_imported_roads"):
        search_status = "region_mapped_no_imported_roads"
    else:
        search_status = "no_matching_roads_in_db"
    return {
        "items": [],
        "total_groups": 0,
        "limit": limit,
        "offset": offset,
        "group_by": group_by,
        "search_status": search_status,
        "search_scope": search_scope,
        "location_context": location_context,
        "gps_ranking_applied": gps_ranking_applied,
        "gps_overridden_by_explicit_location": gps_overridden_by_explicit_location,
        "active_region_only_filter": False,
    }


def search_roads(
    session: Session,
    *,
    q: str = "",
    state_id: str = "",
    district_id: str = "",
    region_id: str = "",
    condition_filter: str = "",
    highway_filter: str = "",
    priority_filter: str = "",
    user_lat: Optional[float] = None,
    user_lon: Optional[float] = None,
    group_by: str = "corridor",
    limit: int = 25,
    offset: int = 0,
    allowed_region_ids: Optional[List[str]] = None,
) -> Dict[str, object]:
    """
    Query matching road segments across the entire imported GIS database (not filtered by
    SRAMS jurisdiction activation), extract explicit location qualifiers (`MG Road, Bengaluru`,
    `Roads in Delhi`), let explicit locations override GPS priority, rank by relevance +
    optional GPS proximity, and separate jurisdiction activation from assessment availability.
    """
    db_key = _db_key(session)
    dialect_name = session.get_bind().dialect.name
    cache_gen = get_gis_cache_generation()
    has_location = user_lat is not None and user_lon is not None

    cache_key = (
        db_key,
        cache_gen,
        q,
        state_id,
        district_id,
        region_id,
        condition_filter,
        highway_filter,
        priority_filter,
        round(float(user_lat), 4) if has_location else None,
        round(float(user_lon), 4) if has_location else None,
        group_by,
        int(limit),
        int(offset),
        tuple(allowed_region_ids or ()),
    )
    now_t = time.monotonic()
    cached = _cache_get(cache_key, now_t)
    if cached is not None:
        return cached

    has_meta_table = _has_metadata_table(session, db_key)
    intent = parse_query_intent(q)
    raw_q = str(intent["raw"])
    road_q = str(intent.get("road_query") or "").strip()
    location_query = intent.get("location_query")
    is_location_only = bool(intent.get("is_location_only_query"))

    location_context: Optional[Dict[str, object]] = None
    location_region_ids: List[str] = []
    if location_query:
        location_context = _resolve_location_query(session, str(location_query), dialect_name)
        location_region_ids = list(location_context.get("region_ids") or [])
    elif state_id or district_id or region_id:
        location_context = _describe_explicit_region_filters(
            session,
            state_id=state_id,
            district_id=district_id,
            region_id=region_id,
        )

    has_explicit_location = bool(location_query or state_id or district_id or region_id)
    gps_overridden_by_explicit_location = bool(has_location and has_explicit_location)
    gps_ranking_applied = bool(has_location and not has_explicit_location)

    if allowed_region_ids:
        search_scope = "administrator_jurisdiction"
    elif location_query:
        search_scope = "explicit_location"
    elif state_id or district_id or region_id:
        search_scope = "explicit_region_filter"
    else:
        search_scope = "national"

    # If user explicitly named a city/state that didn't resolve to any mapped admin_region, return honest empty
    if location_query and not (location_context and location_context.get("matched")):
        empty = _format_empty_search_response(
            limit=limit,
            offset=offset,
            group_by=group_by,
            search_scope=search_scope,
            location_context=location_context,
            gps_ranking_applied=gps_ranking_applied,
            gps_overridden_by_explicit_location=gps_overridden_by_explicit_location,
        )
        _cache_put(cache_key, now_t, empty)
        return dict(empty)

    # If explicit city/state resolved in admin_regions but has zero imported road records, fail cleanly
    if location_query and location_context and location_context.get("matched") and not location_context.get("has_imported_roads"):
        empty = _format_empty_search_response(
            limit=limit,
            offset=offset,
            group_by=group_by,
            search_scope=search_scope,
            location_context=location_context,
            gps_ranking_applied=gps_ranking_applied,
            gps_overridden_by_explicit_location=gps_overridden_by_explicit_location,
        )
        _cache_put(cache_key, now_t, empty)
        return dict(empty)

    id_lookup_text = road_q or raw_q
    exact_segment_id = len(id_lookup_text) == 36 and id_lookup_text.count("-") == 4
    exact_way_id = id_lookup_text.isdigit() and len(id_lookup_text) >= 5
    exact_identifier_lookup = exact_segment_id or exact_way_id

    # Stage 1: Resolve matching OSM way IDs from compact `road_way_metadata`
    matched_meta_by_way: Dict[int, RoadWayMetadata] = {}
    matched_way_ids: List[int] = []
    use_indexed_way_only = False

    if road_q and not is_location_only and not exact_identifier_lookup and has_meta_table:
        meta_ors = []
        for term in intent["all_terms"]:
            pat = f"%{term}%"
            meta_ors.append(_pattern_match(RoadWayMetadata.search_text, pat, dialect_name))
            meta_ors.append(_pattern_match(RoadWayMetadata.normalized_refs, pat, dialect_name))
        tokens = list(intent["tokens"])
        if len(tokens) >= 2:
            # Order-independent multi-token match ("Road Karve" <-> "Karve Road")
            meta_ors.append(
                and_(*[_pattern_match(RoadWayMetadata.search_text, f"%{tok}%", dialect_name) for tok in tokens])
            )

        if meta_ors:
            meta_rows = (
                session.execute(select(RoadWayMetadata).where(or_(*meta_ors))).scalars().all()
            )
            for m in meta_rows:
                wid = int(m.osm_way_id)
                matched_meta_by_way[wid] = m
                matched_way_ids.append(wid)

        use_indexed_way_only = _all_named_ways_enriched(session, db_key, cache_gen)
        if use_indexed_way_only and not matched_way_ids:
            empty = _format_empty_search_response(
                limit=limit,
                offset=offset,
                group_by=group_by,
                search_scope=search_scope,
                location_context=location_context,
                gps_ranking_applied=gps_ranking_applied,
                gps_overridden_by_explicit_location=gps_overridden_by_explicit_location,
            )
            _cache_put(cache_key, now_t, empty)
            return dict(empty)

    cols = [
        RoadSegment.segment_id,
        RoadSegment.primary_osm_way_id,
        RoadSegment.road_name,
        RoadSegment.road_ref,
        RoadSegment.highway,
        RoadSegment.condition,
        RoadSegment.assessment_status,
        RoadSegment.last_assessed_at,
        RoadSegment.maintenance_priority,
        RoadSegment.segment_length_m,
        RoadSegment.min_lon,
        RoadSegment.min_lat,
        RoadSegment.max_lon,
        RoadSegment.max_lat,
        RoadSegment.country_region_id,
        RoadSegment.state_region_id,
        RoadSegment.district_region_id,
        RoadSegment.subdistrict_region_id,
        RoadSegment.municipality_region_id,
    ]
    stmt = select(*cols).where(RoadSegment.active.is_(True))

    if allowed_region_ids:
        stmt = stmt.where(
            or_(
                RoadSegment.country_region_id.in_(allowed_region_ids),
                RoadSegment.state_region_id.in_(allowed_region_ids),
                RoadSegment.district_region_id.in_(allowed_region_ids),
                RoadSegment.subdistrict_region_id.in_(allowed_region_ids),
                RoadSegment.municipality_region_id.in_(allowed_region_ids),
            )
        )
    if location_region_ids:
        stmt = stmt.where(
            or_(
                RoadSegment.country_region_id.in_(location_region_ids),
                RoadSegment.state_region_id.in_(location_region_ids),
                RoadSegment.district_region_id.in_(location_region_ids),
                RoadSegment.subdistrict_region_id.in_(location_region_ids),
                RoadSegment.municipality_region_id.in_(location_region_ids),
            )
        )
    if state_id:
        stmt = stmt.where(RoadSegment.state_region_id == state_id)
    if district_id:
        stmt = stmt.where(RoadSegment.district_region_id == district_id)
    if region_id:
        stmt = stmt.where(
            or_(
                RoadSegment.country_region_id == region_id,
                RoadSegment.state_region_id == region_id,
                RoadSegment.district_region_id == region_id,
                RoadSegment.subdistrict_region_id == region_id,
                RoadSegment.municipality_region_id == region_id,
            )
        )
    if condition_filter and condition_filter in VALID_CONDITIONS:
        stmt = stmt.where(RoadSegment.condition == condition_filter)
    if highway_filter:
        hws = [h.strip().lower() for h in highway_filter.split(",") if h.strip()]
        if hws:
            stmt = stmt.where(RoadSegment.highway.in_(hws))
    if priority_filter:
        prios = [p.strip().lower() for p in priority_filter.split(",") if p.strip()]
        if prios:
            stmt = stmt.where(RoadSegment.maintenance_priority.in_(prios))

    if road_q and not is_location_only:
        if exact_segment_id:
            stmt = stmt.where(RoadSegment.segment_id == id_lookup_text)
        elif exact_way_id:
            stmt = stmt.where(
                or_(
                    RoadSegment.primary_osm_way_id == int(id_lookup_text),
                    RoadSegment.segment_id == id_lookup_text,
                )
            )
        elif use_indexed_way_only:
            stmt = stmt.where(RoadSegment.primary_osm_way_id.in_(matched_way_ids))
        else:
            or_clauses = [RoadSegment.segment_id == id_lookup_text]
            if matched_way_ids:
                or_clauses.append(RoadSegment.primary_osm_way_id.in_(matched_way_ids))
            for term in intent["all_terms"]:
                pat = f"%{term}%"
                or_clauses.append(_pattern_match(RoadSegment.road_name, pat, dialect_name))
                or_clauses.append(_pattern_match(RoadSegment.road_ref, pat, dialect_name))
            tokens = list(intent["tokens"])
            if len(tokens) >= 2:
                or_clauses.append(
                    and_(*[_pattern_match(RoadSegment.road_name, f"%{tok}%", dialect_name) for tok in tokens])
                )
            stmt = stmt.where(or_(*or_clauses))

    fetch_cap = MAX_CANDIDATE_ROWS if (group_by != "segment" and not exact_identifier_lookup) else (offset + limit)
    if group_by == "segment" and not exact_identifier_lookup:
        stmt = stmt.order_by(RoadSegment.road_name.asc(), RoadSegment.segment_id.asc())

    rows = session.execute(stmt.limit(fetch_cap)).all()
    if not rows:
        empty = _format_empty_search_response(
            limit=limit,
            offset=offset,
            group_by=group_by,
            search_scope=search_scope,
            location_context=location_context,
            gps_ranking_applied=gps_ranking_applied,
            gps_overridden_by_explicit_location=gps_overridden_by_explicit_location,
        )
        _cache_put(cache_key, now_t, empty)
        return dict(empty)

    # Fetch any missing metadata rows by primary key if searched without `road_q` or via identifier
    if has_meta_table:
        missing_wids = {int(r.primary_osm_way_id) for r in rows} - set(matched_meta_by_way.keys())
        if missing_wids:
            extra_metas = (
                session.execute(
                    select(RoadWayMetadata).where(RoadWayMetadata.osm_way_id.in_(list(missing_wids)))
                )
                .scalars()
                .all()
            )
            for m in extra_metas:
                matched_meta_by_way[int(m.osm_way_id)] = m

    reg_ids = set()
    for r in rows:
        for rid in (
            r.country_region_id,
            r.state_region_id,
            r.district_region_id,
            r.subdistrict_region_id,
            r.municipality_region_id,
        ):
            if rid:
                reg_ids.add(rid)
    region_names: Dict[str, str] = {}
    region_statuses: Dict[str, str] = {}
    if reg_ids:
        for rid, rname, ract in session.execute(
            select(AdminRegion.region_id, AdminRegion.name, AdminRegion.activation_status).where(
                AdminRegion.region_id.in_(list(reg_ids))
            )
        ).all():
            region_names[rid] = rname
            region_statuses[rid] = str(ract or "inactive").lower()

    scored_segments: List[dict] = []
    for r in rows:
        meta = matched_meta_by_way.get(int(r.primary_osm_way_id))
        score, matched_via = _score_row_match(r, meta, intent) if (road_q and not is_location_only) else (100, [])
        if road_q and not is_location_only and score <= 20 and not matched_via:
            continue
        cx = round((float(r.min_lon) + float(r.max_lon)) / 2.0, 6)
        cy = round((float(r.min_lat) + float(r.max_lat)) / 2.0, 6)
        dist_km = (
            round(haversine_distance_m(float(user_lon), float(user_lat), cx, cy) / 1000.0, 3)
            if has_location
            else None
        )
        juris_rid = (
            r.municipality_region_id
            or r.subdistrict_region_id
            or r.district_region_id
            or r.state_region_id
            or r.country_region_id
        )
        juris_status = region_statuses.get(juris_rid or "", "inactive")
        juris_active = juris_status == "active"
        seg_assessed = (
            str(r.assessment_status or "unverified").lower() != "unverified"
            or r.last_assessed_at is not None
        )
        scored_segments.append(
            {
                "segment_id": r.segment_id,
                "primary_osm_way_id": int(r.primary_osm_way_id),
                "road_name": r.road_name,
                "name_en": meta.name_en if meta else None,
                "name_mr": meta.name_mr if meta else None,
                "official_name": meta.official_name if meta else None,
                "alt_name": meta.alt_name if meta else None,
                "road_ref": r.road_ref or (meta.raw_ref if meta else None),
                "ref_old": meta.ref_old if meta else None,
                "int_ref": meta.int_ref if meta else None,
                "highway": r.highway,
                "condition": r.condition,
                "assessment_status": r.assessment_status,
                "maintenance_priority": r.maintenance_priority,
                "segment_length_m": round(float(r.segment_length_m), 2),
                "bbox": [float(r.min_lon), float(r.min_lat), float(r.max_lon), float(r.max_lat)],
                "center": [cx, cy],
                "distance_km": dist_km,
                "state_region_id": r.state_region_id,
                "district_region_id": r.district_region_id,
                "municipality_region_id": r.municipality_region_id,
                "state_name": region_names.get(r.state_region_id or ""),
                "district_name": region_names.get(r.district_region_id or ""),
                "municipality_name": region_names.get(r.municipality_region_id or ""),
                "locality": region_names.get(r.municipality_region_id or "")
                or region_names.get(r.district_region_id or ""),
                "road_exists_in_db": True,
                "jurisdiction_active": juris_active,
                "jurisdiction_status": juris_status,
                "srams_intelligence_available": juris_active,
                "assessment_available": seg_assessed,
                "matched_via": matched_via,
                "_score": score,
            }
        )

    if not scored_segments:
        empty = _format_empty_search_response(
            limit=limit,
            offset=offset,
            group_by=group_by,
            search_scope=search_scope,
            location_context=location_context,
            gps_ranking_applied=gps_ranking_applied,
            gps_overridden_by_explicit_location=gps_overridden_by_explicit_location,
        )
        _cache_put(cache_key, now_t, empty)
        return dict(empty)

    if group_by == "segment" or exact_identifier_lookup:
        scored_segments.sort(
            key=lambda s: (
                -s["_score"],
                (s["distance_km"] if (gps_ranking_applied and s["distance_km"] is not None) else 1e9),
                s["road_name"] or "",
            )
        )
        paged = scored_segments[offset : offset + limit]
        for s in paged:
            s.pop("_score", None)
            s["result_type"] = "segment"
            s["assessment_summary"] = {
                "assessed_segments": 1 if s["assessment_available"] else 0,
                "unassessed_segments": 0 if s["assessment_available"] else 1,
                "total_segments": 1,
                "status": "assessed" if s["assessment_available"] else "unassessed",
            }
        out = {
            "items": paged,
            "total_groups": len(scored_segments),
            "limit": limit,
            "offset": offset,
            "group_by": "segment",
            "search_status": "matches_found",
            "search_scope": search_scope,
            "location_context": location_context,
            "gps_ranking_applied": gps_ranking_applied,
            "gps_overridden_by_explicit_location": gps_overridden_by_explicit_location,
            "active_region_only_filter": False,
        }
        _cache_put(cache_key, now_t, out)
        return dict(out)

    groups: Dict[Tuple[str, str, str], List[dict]] = defaultdict(list)
    for seg in scored_segments:
        ref_key = ""
        if intent["is_ref_query"] and seg["road_ref"]:
            ref_toks = expand_ref_tokens(seg["road_ref"], seg["ref_old"], seg["int_ref"])
            comp = str(intent["compact"]).upper()
            ref_key = next((t for t in ref_toks if " " not in t and "-" not in t and comp in t), seg["road_ref"])
        name_key = normalize_text(seg["road_name"] or seg["alt_name"] or seg["official_name"])
        if not name_key and not ref_key:
            key_label = f"way:{seg['primary_osm_way_id']}"
        elif intent["is_ref_query"] and ref_key:
            key_label = f"ref:{ref_key}|name:{name_key or seg['road_ref']}"
        else:
            key_label = f"name:{name_key or ref_key}|ref:{ref_key}"
        juris_key = seg["municipality_region_id"] or seg["district_region_id"] or seg["state_region_id"] or ""
        groups[(key_label, seg["highway"] if not name_key else "", juris_key)].append(seg)

    corridor_items: List[dict] = []
    for _gk, segs in groups.items():
        if gps_ranking_applied:
            rep = min(segs, key=lambda s: (s["distance_km"] if s["distance_km"] is not None else 1e9))
        else:
            mid_idx = len(segs) // 2
            rep = sorted(segs, key=lambda s: (s["center"][0], s["center"][1]))[mid_idx]

        max_score = max(s["_score"] for s in segs)
        total_len = round(sum(s["segment_length_m"] for s in segs), 2)
        min_lon = min(s["bbox"][0] for s in segs)
        min_lat = min(s["bbox"][1] for s in segs)
        max_lon = max(s["bbox"][2] for s in segs)
        max_lat = max(s["bbox"][3] for s in segs)

        cond_counts = Counter(s["condition"] for s in segs)
        worst_cond = max(segs, key=lambda s: _CONDITION_SEVERITY.get(s["condition"], 0))["condition"]
        highest_prio = max(segs, key=lambda s: _PRIORITY_ORDER.get(s["maintenance_priority"], 0))[
            "maintenance_priority"
        ]

        assessed_cnt = sum(1 for s in segs if s["assessment_available"])
        unassessed_cnt = len(segs) - assessed_cnt
        if assessed_cnt == 0:
            assess_state = "unassessed"
        elif assessed_cnt == len(segs):
            assess_state = "assessed"
        else:
            assess_state = "partially_assessed"

        any_juris_active = any(s["jurisdiction_active"] for s in segs)
        juris_status = "active" if any_juris_active else rep["jurisdiction_status"]

        matched_reasons = []
        seen_r = set()
        for s in segs:
            for r in s["matched_via"]:
                if r not in seen_r:
                    seen_r.add(r)
                    matched_reasons.append(r)
                if len(matched_reasons) >= 6:
                    break
            if len(matched_reasons) >= 6:
                break

        alt_name = next((s["alt_name"] for s in segs if s["alt_name"]), None)
        name_mr = next((s["name_mr"] for s in segs if s["name_mr"]), None)
        road_name = next((s["road_name"] for s in segs if s["road_name"]), None)
        road_ref = next((s["road_ref"] for s in segs if s["road_ref"]), None)
        ref_old = next((s["ref_old"] for s in segs if s["ref_old"]), None)
        int_ref = next((s["int_ref"] for s in segs if s["int_ref"]), None)
        display_name = road_name or alt_name or road_ref or f"OSM Way {rep['primary_osm_way_id']}"
        if road_ref and road_name and road_ref not in road_name:
            display_title = f"{road_name} ({road_ref})"
        elif alt_name and road_name and alt_name.lower() not in road_name.lower():
            display_title = f"{road_name} ({alt_name})"
        else:
            display_title = display_name

        portions = _cluster_portions(segs)

        corridor_items.append(
            {
                "result_type": "corridor",
                "segment_id": rep["segment_id"],
                "representative_segment_id": rep["segment_id"],
                "segment_ids": [s["segment_id"] for s in segs[:500]],
                "segment_count": len(segs),
                "total_length_m": total_len,
                "road_name": road_name,
                "display_title": display_title,
                "alt_name": alt_name,
                "name_mr": name_mr,
                "road_ref": road_ref,
                "ref_old": ref_old,
                "int_ref": int_ref,
                "highway": rep["highway"],
                "condition": worst_cond,
                "condition_counts": {
                    "green": cond_counts.get("green", 0),
                    "yellow": cond_counts.get("yellow", 0),
                    "red": cond_counts.get("red", 0),
                    "grey": cond_counts.get("grey", 0),
                },
                "maintenance_priority": highest_prio,
                "segment_length_m": total_len,
                "bbox": [min_lon, min_lat, max_lon, max_lat],
                "portions": portions,
                "has_disconnected_portions": len(portions) > 1,
                "center": rep["center"],
                "distance_km": rep["distance_km"],
                "state_region_id": rep["state_region_id"],
                "district_region_id": rep["district_region_id"],
                "municipality_region_id": rep["municipality_region_id"],
                "state_name": rep["state_name"],
                "district_name": rep["district_name"],
                "municipality_name": rep["municipality_name"],
                "locality": rep["locality"],
                "primary_osm_way_id": rep["primary_osm_way_id"],
                "road_exists_in_db": True,
                "jurisdiction_active": any_juris_active,
                "jurisdiction_status": juris_status,
                "srams_intelligence_available": any_juris_active,
                "assessment_available": assessed_cnt > 0,
                "assessment_summary": {
                    "assessed_segments": assessed_cnt,
                    "unassessed_segments": unassessed_cnt,
                    "total_segments": len(segs),
                    "status": assess_state,
                },
                "matched_via": matched_reasons,
                "_sort": (
                    -max_score,
                    (rep["distance_km"] if (gps_ranking_applied and rep["distance_km"] is not None) else 1e9),
                    -len(segs),
                    display_title,
                ),
            }
        )

    corridor_items.sort(key=lambda item: item["_sort"])
    paged = corridor_items[offset : offset + limit]
    for item in paged:
        item.pop("_sort", None)

    out = {
        "items": paged,
        "total_groups": len(corridor_items),
        "limit": limit,
        "offset": offset,
        "group_by": "corridor",
        "search_status": "matches_found",
        "search_scope": search_scope,
        "location_context": location_context,
        "gps_ranking_applied": gps_ranking_applied,
        "gps_overridden_by_explicit_location": gps_overridden_by_explicit_location,
        "active_region_only_filter": False,
    }
    _cache_put(cache_key, now_t, out)
    return dict(out)
