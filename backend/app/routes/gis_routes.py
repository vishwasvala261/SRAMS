"""National GIS REST & Mapbox Vector Tile (`/api/v1/`) routes."""

from datetime import datetime, timezone
import json
import math
import os
import re
from typing import Dict, List, Optional, Tuple
import unicodedata
from urllib.parse import quote

from flask import Blueprint, Response, current_app, jsonify, request, send_file
from shapely import wkt as shapely_wkt
from shapely.geometry import box, mapping
from sqlalchemy import and_, case, func, inspect as sa_inspect, or_, select
from sqlalchemy.orm import defer

from ..gis.ai_damage_service import detect_road_damage
from ..gis.assessment_service import (
    compute_perceptual_digest,
    compute_segment_rhi_breakdown,
    detect_duplicate_report,
    match_report_to_segment,
    process_image_privacy,
    recalculate_segment_assessment,
)
from ..gis.boundaries import normalize_region_key
from ..gis.constants import (
    ASSESSMENT_VERIFIED,
    PRIVACY_PROCESSOR_VERSION,
    ROAD_IMPORTANCE_WEIGHTS,
    VALID_CONDITIONS,
    VALID_ISSUE_TYPES,
    VALID_PRIORITIES,
    VALID_WORK_STATUSES,
)
from ..gis.privacy_service import sanitize_and_redact_image
from ..gis.mvt_service import (
    generate_vector_tile,
    invalidate_mvt_boundary_cache,
    invalidate_mvt_tile_cache,
    validate_tile_coords,
)
from ..gis.national_overview import (
    build_national_overview,
    classify_region_intelligence,
    compute_activation_lookup,
    get_active_coverage_entries,
    get_cached_global_summary,
    invalidate_activation_cache,
)
from ..gis.search_normalizer import normalize_text, parse_query_intent
from ..gis.search_service import invalidate_search_cache, search_roads
from ..gis.place_search_service import PlaceSearchError, search_authorized_places
from ..gis.osm_road_discovery import OSMDiscoveryError, discover_roads
from ..gis.inspection_location import validate_inspection_location
from ..models import Department, Engineer
from ..models.auth_roles import CivilEngineer, RoadMaintenanceAction
from ..services.assignment_service import AssignmentError
from ..services.auth_service import AuthError, extract_bearer_token, resolve_department_gis_scope
from ..utils.session_manager import (
    MUTATING_METHODS,
    is_valid_csrf_request,
    read_browser_session_token,
    read_engineer_session_token,
)
from ..models.gis import (
    AdminRegion,
    AiDetectionResult,
    CitizenReport,
    GisSourceMapping,
    ImagePrivacyRecord,
    RoadAssessment,
    RoadCorridor,
    RoadSegment,
    RoadSegmentSource,
    RoadWayMetadata,
    has_road_corridor_schema,
    road_segment_load_options,
    safe_segment_road_id,
)
from ..models.gis_types import bbox_filter_clause

bp = Blueprint("gis_v1", __name__, url_prefix="/api/v1")

MAX_BBOX_SPAN_DEG = 6.0  # prevents full-India GeoJSON dumps in a single request
MAX_SEGMENT_LIMIT = 1500
DEFAULT_SEGMENT_LIMIT = 500


def _ok(data, status: int = 200):
    resp = jsonify({"success": True, "data": data})
    resp.status_code = status
    return resp


def _err(status: int, code: str, message: str):
    resp = jsonify({"success": False, "error": {"code": code, "message": message}})
    resp.status_code = status
    return resp


def _db_session_or_error():
    db = current_app.extensions["srams"]["database"]
    if not db.is_configured:
        return None
    return db


def _serialize_ai_detection(det: AiDetectionResult) -> Dict[str, object]:
    bbox_parsed = None
    if det.bounding_box:
        try:
            bbox_parsed = json.loads(det.bounding_box)
        except Exception:
            bbox_parsed = det.bounding_box
    return {
        "detection_id": det.detection_id,
        "report_id": det.report_id,
        "attachment_id": getattr(det, "attachment_id", None),
        "image_location": getattr(det, "image_location", None),
        "segment_id": getattr(det, "segment_id", None),
        "latitude": getattr(det, "latitude", None),
        "longitude": getattr(det, "longitude", None),
        "class_id": getattr(det, "class_id", None),
        "damage_type": det.damage_type,
        "severity": det.severity,
        "severity_score": getattr(det, "severity_score", None),
        "extent": getattr(det, "extent", None),
        "area_percentage": getattr(det, "area_percentage", None),
        "confidence": round(float(det.confidence or 0.0), 4),
        "bounding_box": bbox_parsed,
        "model_version": det.model_version,
        "created_at": det.created_at.isoformat() if det.created_at else None,
    }


def _parse_bbox(raw_bbox: str) -> Tuple[float, float, float, float]:
    parts = [p.strip() for p in str(raw_bbox or "").split(",")]
    if len(parts) != 4:
        raise ValueError("bbox must be 'min_lon,min_lat,max_lon,max_lat'.")
    min_lon, min_lat, max_lon, max_lat = (float(x) for x in parts)
    if not (-180.0 <= min_lon < max_lon <= 180.0 and -90.0 <= min_lat < max_lat <= 90.0):
        raise ValueError("bbox coordinates are out of valid geographic bounds.")
    return min_lon, min_lat, max_lon, max_lat


def _serialize_region(
    reg: AdminRegion,
    include_geometry: bool = False,
    activation_lookup: Optional[Dict[str, object]] = None,
) -> Dict[str, object]:
    out = {
        "region_id": reg.region_id,
        "name": reg.name,
        "region_type": reg.region_type,
        "admin_level": reg.admin_level,
        "parent_region_id": reg.parent_region_id,
        "country_code": reg.country_code,
        "osm_relation_id": reg.osm_relation_id,
        "lgd_code": reg.lgd_code,
        "lgd_match_status": reg.lgd_match_status,
        "verification_status": reg.verification_status,
        "activation_status": reg.activation_status,
        "activated_at": reg.activated_at.isoformat() if reg.activated_at else None,
        "bbox": [reg.min_lon, reg.min_lat, reg.max_lon, reg.max_lat],
    }
    if activation_lookup is not None:
        out.update(
            classify_region_intelligence(
                region_id=reg.region_id,
                region_type=reg.region_type,
                activation_status=reg.activation_status,
                verification_status=reg.verification_status,
                lgd_match_status=reg.lgd_match_status,
                lookup=activation_lookup,
            )
        )
    if include_geometry:
        out["geometry"] = mapping(shapely_wkt.loads(reg.geometry))
    return out


def _segment_geojson_feature(seg: RoadSegment) -> Dict[str, object]:
    return {
        "type": "Feature",
        "id": seg.segment_id,
        "geometry": mapping(shapely_wkt.loads(seg.geometry)),
        "properties": {
            "entity_type": "road_segment",
            "segment_id": seg.segment_id,
            "road_id": safe_segment_road_id(seg),
            "segment_key": seg.segment_key,
            "road_name": seg.road_name,
            "road_ref": seg.road_ref,
            "highway": seg.highway,
            "network_layer": seg.network_layer,
            "surface": seg.surface,
            "lanes": seg.lanes,
            "maxspeed": seg.maxspeed,
            "oneway": seg.oneway,
            "bridge": seg.bridge,
            "tunnel": seg.tunnel,
            "segment_length_m": round(float(seg.segment_length_m), 2),
            "condition": seg.condition,
            "assessment_status": seg.assessment_status,
            "report_count": int(seg.report_count),
            "maintenance_priority": seg.maintenance_priority,
            "maintenance_priority_score": seg.maintenance_priority_score,
            "state_region_id": seg.state_region_id,
            "district_region_id": seg.district_region_id,
            "subdistrict_region_id": seg.subdistrict_region_id,
            "municipality_region_id": seg.municipality_region_id,
            "primary_osm_way_id": seg.primary_osm_way_id,
        },
    }


# ------------------------------------------------------------------ Regions
@bp.get("/inspection-locations/search")
def search_inspection_locations():
    """Search actual geographic records, restricted to the authenticated administrator's scope."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")
    try:
        principal = _resolve_staff_principal_from_request(required_roles=("administration",), optional=False)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)
    query = request.args.get("q", "").strip()
    if len(query) < 2 or len(query) > 120:
        return _err(400, "INVALID_QUERY", "Enter a search term between 2 and 120 characters.")
    department_id = str(principal.get("department_id") or "").strip()
    with db.session() as session:
        department = session.execute(
            select(Department).where(Department.department_id == department_id)
        ).scalar_one_or_none()
        if department is None:
            return _err(403, "JURISDICTION_UNAVAILABLE", "Administrator jurisdiction could not be verified.")
        try:
            gis_config = current_app.extensions["srams"]["config"]
            data = search_authorized_places(
                session,
                department,
                query,
                provider_url=("" if request.args.get("internal_only") == "1" else getattr(gis_config, "gis_place_search_url", "")),
                provider_contact=getattr(gis_config, "gis_place_search_contact", ""),
                provider_timeout=float(getattr(gis_config, "gis_place_search_timeout_seconds", 5.0)),
            )
        except PlaceSearchError as exc:
            return _err(403, "JURISDICTION_UNAVAILABLE", str(exc))
    return _ok(data)


@bp.get("/osm/roads/search")
def discover_osm_roads():
    """Return temporary, bounded OSM road features for the authenticated admin map."""
    try:
        _resolve_staff_principal_from_request(required_roles=("administration",), optional=False)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    query = request.args.get("q", "").strip()
    raw_bbox = request.args.get("bbox", "").strip()
    if not query and not raw_bbox:
        return _err(400, "INVALID_QUERY", "Provide a road/place query or a small map viewport.")
    bounds = None
    if raw_bbox:
        try:
            bounds = _parse_bbox(raw_bbox)
        except ValueError as exc:
            return _err(400, "INVALID_BBOX", str(exc))
    config = current_app.extensions["srams"]["config"]
    hosted_key = getattr(config, "gis_osm_hosted_api_key", "").strip()
    hosted_base = getattr(config, "gis_osm_hosted_base_url", "https://api.overpass.ch/v1").rstrip("/")
    # The managed Overpass interpreter uses a key-in-path URL. Keep the credential
    # server-side; discovery errors intentionally do not echo the provider URL.
    if hosted_key:
        encoded_key = quote(hosted_key, safe="")
        overpass_url = f"{hosted_base}/{encoded_key}/interpreter"
        geocoder_url = f"{hosted_base}/{encoded_key}/nominatim/search"
    elif getattr(config, "gis_osm_public_fallback_enabled", False):
        overpass_url = getattr(config, "gis_osm_overpass_url", "")
        geocoder_url = getattr(config, "gis_osm_geocoder_url", "")
    else:
        return _err(
            503,
            "OSM_PROVIDER_NOT_CONFIGURED",
            "Configure the hosted OSM provider key or explicitly enable the public fallback.",
        )
    try:
        data = discover_roads(
            query=query,
            bbox=bounds,
            geocoder_url=geocoder_url,
            overpass_url=overpass_url,
            user_agent=getattr(config, "gis_osm_discovery_user_agent", "SRAMS-Road-Discovery/1.0"),
            timeout=float(getattr(config, "gis_osm_discovery_timeout_seconds", 12.0)),
        )
    except OSMDiscoveryError as exc:
        return _err(502, "OSM_PROVIDER_UNAVAILABLE", str(exc))
    return _ok(data)


@bp.post("/inspection-locations/validate")
def validate_inspection_location_point():
    """Read-only validation of the exact currently selected point; road matching is separate."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")
    try:
        principal = _resolve_staff_principal_from_request(
            required_roles=("administration", "civil_engineer"), optional=False
        )
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _err(400, "INVALID_LOCATION", "Provide a location object.")
    department_id = str(principal.get("department_id") or "").strip()
    with db.session() as session:
        department = session.execute(
            select(Department).where(Department.department_id == department_id)
        ).scalar_one_or_none()
        if department is None:
            return _err(403, "JURISDICTION_UNAVAILABLE", "Staff jurisdiction could not be verified.")
        manual_pin = {
            "latitude": payload.get("latitude"),
            "longitude": payload.get("longitude"),
            "road_id": None,
            "road_segment_id": None,
            "location_match_status": "unmatched",
            "location_source": "manual_pin",
            "manual_pin_confirmed": True,
            "admin_region_id": payload.get("admin_region_id"),
        }
        try:
            validated = validate_inspection_location(session, department, manual_pin)
        except ValueError as exc:
            return _err(400, "LOCATION_NOT_AUTHORIZED", str(exc))
    return _ok({
        "valid": True,
        "validation_scope": "verified_administrative_region",
        "admin_region_id": validated.get("admin_region_id"),
        "admin_region_name": validated.get("admin_region_name"),
        "latitude": validated["latitude"],
        "longitude": validated["longitude"],
        "location_match_status": "unmatched",
    })


@bp.get("/assignments/assigned-roads")
def list_assigned_roads_for_assignments():
    """Return distinct valid roads that already have department inspection assignments."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")
    try:
        principal = _resolve_staff_principal_from_request(required_roles=("administration",), optional=False)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    query_text = request.args.get("q", "").strip()
    if len(query_text) > 150:
        return _err(400, "INVALID_QUERY", "Search query must be 150 characters or fewer.")
    try:
        limit = min(max(int(request.args.get("limit", "200")), 1), 500)
    except ValueError:
        return _err(400, "INVALID_LIMIT", "Invalid limit parameter.")

    allowed_region_ids = _extract_authorized_region_ids(principal)
    assignments_svc = current_app.extensions["srams"]["assignments"]
    try:
        data = assignments_svc.list_assigned_roads(
            principal,
            allowed_region_ids=allowed_region_ids,
            query=query_text,
            limit=limit,
        )
    except AssignmentError as exc:
        return _err(exc.status, exc.code, exc.message)
    except Exception:
        current_app.logger.exception("Unexpected error loading assigned roads")
        return _err(
            500,
            "ASSIGNED_ROADS_LOAD_FAILED",
            "Unable to load previously assigned roads right now.",
        )

    data["authorized_jurisdiction"] = principal.get("governing_body_name")
    resp = _ok(data)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.get("/regions")
def list_regions():
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    region_type = request.args.get("region_type", "").strip()
    parent_id = request.args.get("parent_id", "").strip()
    query_text = request.args.get("q", "").strip()
    include_geom = request.args.get("include_geometry", "0") == "1"
    try:
        limit = min(max(int(request.args.get("limit", "100")), 1), 500)
        offset = max(int(request.args.get("offset", "0")), 0)
    except ValueError:
        return _err(400, "INVALID_PAGINATION", "Invalid limit or offset.")

    with db.session() as session:
        lookup = compute_activation_lookup(session)
        stmt = select(AdminRegion)
        if not include_geom:
            stmt = stmt.options(defer(AdminRegion.geometry))
        if region_type:
            types = [t.strip() for t in region_type.split(",") if t.strip()]
            stmt = stmt.where(AdminRegion.region_type.in_(types))
        if parent_id:
            stmt = stmt.where(AdminRegion.parent_region_id == parent_id)
        if query_text:
            stmt = stmt.where(AdminRegion.name.ilike(f"%{query_text}%"))
        stmt = stmt.order_by(AdminRegion.name_key.asc(), AdminRegion.region_id.asc()).limit(limit).offset(offset)
        items = [
            _serialize_region(r, include_geometry=include_geom, activation_lookup=lookup)
            for r in session.execute(stmt).scalars()
        ]

    return _ok({"items": items, "limit": limit, "offset": offset})


@bp.get("/regions/<region_id>")
def get_region(region_id: str):
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")
    include_geom = request.args.get("include_geometry", "1") == "1"
    with db.session() as session:
        lookup = compute_activation_lookup(session)
        stmt = select(AdminRegion).where(AdminRegion.region_id == region_id)
        if not include_geom:
            stmt = stmt.options(defer(AdminRegion.geometry))
        reg = session.execute(stmt).scalar_one_or_none()
        if reg is None:
            return _err(404, "REGION_NOT_FOUND", "Administrative region not found.")
        return _ok(_serialize_region(reg, include_geometry=include_geom, activation_lookup=lookup))


@bp.get("/regions/<region_id>/children")
def list_region_children(region_id: str):
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")
    include_geom = request.args.get("include_geometry", "0") == "1"
    with db.session() as session:
        lookup = compute_activation_lookup(session)
        parent = session.execute(
            select(AdminRegion)
            .options(defer(AdminRegion.geometry))
            .where(AdminRegion.region_id == region_id)
        ).scalar_one_or_none()
        if parent is None:
            return _err(404, "REGION_NOT_FOUND", "Administrative region not found.")
        cstmt = (
            select(AdminRegion)
            .where(AdminRegion.parent_region_id == region_id)
            .order_by(AdminRegion.name_key.asc())
        )
        if not include_geom:
            cstmt = cstmt.options(defer(AdminRegion.geometry))
        children = session.execute(cstmt).scalars().all()
        return _ok(
            {
                "parent": _serialize_region(parent, include_geometry=False, activation_lookup=lookup),
                "items": [
                    _serialize_region(c, include_geometry=include_geom, activation_lookup=lookup)
                    for c in children
                ],
            }
        )


# ------------------------------------------------------------------ Road Segments
@bp.get("/road-segments")
def list_road_segments_bbox():
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    raw_segment_ids = request.args.get("segment_ids", "").strip()
    raw_osm_way_id = request.args.get("osm_way_id", "").strip()
    raw_bbox = request.args.get("bbox", "").strip()

    segment_id_list = [s.strip() for s in raw_segment_ids.split(",") if s.strip()] if raw_segment_ids else []
    if len(segment_id_list) > 500:
        segment_id_list = segment_id_list[:500]

    osm_way_id: Optional[int] = None
    if raw_osm_way_id:
        try:
            osm_way_id = int(raw_osm_way_id)
        except ValueError:
            return _err(400, "INVALID_WAY_ID", "osm_way_id must be an integer.")

    bbox_bounds: Optional[Tuple[float, float, float, float]] = None
    if raw_bbox:
        try:
            min_lon, min_lat, max_lon, max_lat = _parse_bbox(raw_bbox)
        except ValueError as exc:
            return _err(400, "INVALID_BBOX", str(exc))
        if (max_lon - min_lon) > MAX_BBOX_SPAN_DEG or (max_lat - min_lat) > MAX_BBOX_SPAN_DEG:
            return _err(
                400,
                "BBOX_TOO_LARGE",
                f"GeoJSON viewport queries are bounded to {MAX_BBOX_SPAN_DEG} degrees; use MVT vector tiles for broader views.",
            )
        bbox_bounds = (min_lon, min_lat, max_lon, max_lat)
    elif not segment_id_list and osm_way_id is None:
        return _err(
            400,
            "BBOX_REQUIRED",
            "A viewport bbox='min_lon,min_lat,max_lon,max_lat' parameter is required.",
        )

    try:
        limit = min(max(int(request.args.get("limit", str(DEFAULT_SEGMENT_LIMIT))), 1), MAX_SEGMENT_LIMIT)
    except ValueError:
        return _err(400, "INVALID_LIMIT", "Invalid limit parameter.")

    condition_filter = request.args.get("condition", "").strip().lower()
    highway_filter = request.args.get("highway", "").strip().lower()
    priority_filter = request.args.get("priority", "").strip().lower()
    region_id = request.args.get("region_id", "").strip()
    network_layer = request.args.get("network_layer", "motorable").strip().lower()

    try:
        principal = _resolve_staff_principal_from_request(optional=True)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)
    authorized_region_ids: Optional[List[str]] = None
    if principal is not None:
        authorized_region_ids = _extract_authorized_region_ids(principal)
        if region_id and region_id not in authorized_region_ids:
            return _err(403, "FORBIDDEN", "Requested region is outside your department's GIS jurisdiction.")
        if not authorized_region_ids:
            return _ok({"type": "FeatureCollection", "features": [], "meta": {"count": 0, "limit": limit}})

    with db.session() as session:
        dialect_name = session.get_bind().dialect.name
        stmt = (
            select(RoadSegment)
            .options(*road_segment_load_options(session))
            .where(
                RoadSegment.active.is_(True),
                RoadSegment.network_layer == network_layer,
            )
        )
        if authorized_region_ids is not None:
            stmt = stmt.where(
                or_(
                    RoadSegment.country_region_id.in_(authorized_region_ids),
                    RoadSegment.state_region_id.in_(authorized_region_ids),
                    RoadSegment.district_region_id.in_(authorized_region_ids),
                    RoadSegment.subdistrict_region_id.in_(authorized_region_ids),
                    RoadSegment.municipality_region_id.in_(authorized_region_ids),
                )
            )
        if bbox_bounds is not None:
            stmt = stmt.where(bbox_filter_clause(RoadSegment, *bbox_bounds, dialect_name))
        if segment_id_list:
            stmt = stmt.where(RoadSegment.segment_id.in_(segment_id_list))
        if osm_way_id is not None:
            stmt = stmt.where(RoadSegment.primary_osm_way_id == osm_way_id)
        if condition_filter:
            conds = [c.strip() for c in condition_filter.split(",") if c.strip() in VALID_CONDITIONS]
            if conds:
                stmt = stmt.where(RoadSegment.condition.in_(conds))
        if highway_filter:
            hws = [h.strip() for h in highway_filter.split(",") if h.strip()]
            if hws:
                stmt = stmt.where(RoadSegment.highway.in_(hws))
        if priority_filter:
            prios = [p.strip() for p in priority_filter.split(",") if p.strip() in VALID_PRIORITIES]
            if prios:
                stmt = stmt.where(RoadSegment.maintenance_priority.in_(prios))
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
        rows = session.execute(stmt.limit(limit)).scalars().all()
        features = [_segment_geojson_feature(seg) for seg in rows]

    return _ok(
        {
            "type": "FeatureCollection",
            "features": features,
            "meta": {"count": len(features), "limit": limit},
        }
    )


@bp.post("/road-segments/batch")
def batch_road_segments():
    """Fetch up to 500 road segments by IDs via JSON body (avoids 414 URI Too Long on long corridors)."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    payload = request.get_json(silent=True) or {}
    raw_ids = payload.get("segment_ids") if isinstance(payload, dict) else None
    if not isinstance(raw_ids, list) or not raw_ids:
        return _err(400, "SEGMENT_IDS_REQUIRED", "Provide a non-empty segment_ids JSON array.")

    try:
        limit = min(max(int(payload.get("limit", DEFAULT_SEGMENT_LIMIT)), 1), MAX_SEGMENT_LIMIT)
    except (TypeError, ValueError):
        return _err(400, "INVALID_LIMIT", "Invalid limit parameter.")

    clean_ids = [str(sid).strip() for sid in raw_ids if str(sid).strip()][:limit]
    if not clean_ids:
        return _err(400, "SEGMENT_IDS_REQUIRED", "No valid segment IDs supplied.")

    try:
        principal = _resolve_staff_principal_from_request(optional=True)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    allowed_region_ids: Optional[List[str]] = None
    if principal is not None:
        allowed_region_ids = _extract_authorized_region_ids(principal)
        if not allowed_region_ids:
            return _ok({"type": "FeatureCollection", "features": [], "meta": {"count": 0, "limit": limit}})

    with db.session() as session:
        stmt = (
            select(RoadSegment)
            .options(*road_segment_load_options(session))
            .where(
                RoadSegment.active.is_(True),
                RoadSegment.segment_id.in_(clean_ids),
            )
        )
        if allowed_region_ids is not None:
            stmt = stmt.where(_segment_in_authorized_or_inherited_region(allowed_region_ids))
        rows = session.execute(stmt).scalars().all()
        features = [_segment_geojson_feature(seg) for seg in rows]

    return _ok(
        {
            "type": "FeatureCollection",
            "features": features,
            "meta": {"count": len(features), "limit": limit},
        }
    )


@bp.get("/road-segments/search")
def search_road_segments():
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    q = request.args.get("q", "").strip()
    state_id = request.args.get("state_id", "").strip()
    district_id = request.args.get("district_id", "").strip()
    region_id = request.args.get("region_id", "").strip()
    condition_filter = request.args.get("condition", "").strip().lower()
    highway_filter = request.args.get("highway", "").strip().lower()
    priority_filter = request.args.get("priority", "").strip().lower()
    group_by = request.args.get("group_by", "corridor").strip().lower()
    if group_by not in {"corridor", "segment"}:
        group_by = "corridor"

    raw_lat = request.args.get("lat", "").strip()
    raw_lon = request.args.get("lon", "").strip()
    user_lat: Optional[float] = None
    user_lon: Optional[float] = None
    if raw_lat or raw_lon:
        try:
            user_lat = float(raw_lat)
            user_lon = float(raw_lon)
            if not (math.isfinite(user_lat) and math.isfinite(user_lon)) or not (-90.0 <= user_lat <= 90.0 and -180.0 <= user_lon <= 180.0):
                raise ValueError("Out of WGS84 range.")
        except ValueError:
            return _err(400, "INVALID_COORDINATES", "Valid numeric lat and lon parameters are required.")

    try:
        limit = min(max(int(request.args.get("limit", "25")), 1), 100)
        offset = max(int(request.args.get("offset", "0")), 0)
    except ValueError:
        return _err(400, "INVALID_PAGINATION", "Invalid limit or offset.")

    if not any((q, state_id, district_id, region_id, condition_filter, highway_filter, priority_filter)):
        return _err(400, "QUERY_REQUIRED", "Provide a search query or region/filter parameter.")

    # Optional server-side staff jurisdiction enforcement when Bearer token or cookie session is present
    try:
        admin_principal = _resolve_staff_principal_from_request(optional=True)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    with db.session() as session:
        if admin_principal is not None:
            allowed_region_ids = _extract_authorized_region_ids(admin_principal)
            if not allowed_region_ids:
                return _ok(
                    {
                        "items": [],
                        "total_groups": 0,
                        "limit": limit,
                        "offset": offset,
                        "group_by": group_by,
                        "search_mode": "administrator_jurisdiction",
                        "authorized_jurisdiction": admin_principal.get("governing_body_name"),
                        "jurisdiction_unmapped_in_gis": True,
                    }
                )
            result = search_roads(
                session,
                q=q,
                state_id="",
                district_id="",
                region_id="",
                condition_filter=condition_filter,
                highway_filter=highway_filter,
                priority_filter=priority_filter,
                user_lat=user_lat,
                user_lon=user_lon,
                group_by=group_by,
                limit=limit,
                offset=offset,
                allowed_region_ids=allowed_region_ids,
            )
            result["search_mode"] = "administrator_jurisdiction"
            result["authorized_jurisdiction"] = admin_principal.get("governing_body_name")
            result["authorized_region_ids"] = allowed_region_ids
        else:
            result = search_roads(
                session,
                q=q,
                state_id=state_id,
                district_id=district_id,
                region_id=region_id,
                condition_filter=condition_filter,
                highway_filter=highway_filter,
                priority_filter=priority_filter,
                user_lat=user_lat,
                user_lon=user_lon,
                group_by=group_by,
                limit=limit,
                offset=offset,
            )
            result["search_mode"] = "civilian_location_aware"
    return _ok(result)


@bp.get("/road-segments/nearest")
def nearest_road_segment():
    """Return a scoped nearest road candidate for a staff-selected map pin."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")
    try:
        principal = _resolve_staff_principal_from_request(optional=False)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    try:
        lat = float(request.args.get("lat", ""))
        lon = float(request.args.get("lon", ""))
        gis_config = current_app.extensions["srams"]["config"]
        configured_distance = float(getattr(gis_config, "gis_gps_match_max_distance_m", 35.0))
        max_distance = float(request.args.get("max_distance_m", str(configured_distance)))
        if not (math.isfinite(lat) and math.isfinite(lon) and math.isfinite(max_distance)):
            raise ValueError
        if not (-90 <= lat <= 90 and -180 <= lon <= 180 and 0 < max_distance <= 100):
            raise ValueError
    except (TypeError, ValueError):
        return _err(400, "INVALID_COORDINATES", "Provide valid WGS84 lat/lon and max_distance_m (0–100).")

    with db.session() as session:
        allowed_ids = _extract_authorized_region_ids(principal)
        if not allowed_ids:
            return _ok({"matched": False, "status": "unmatched_out_of_scope", "segment": None})
        if not sa_inspect(session.get_bind()).has_table("road_segments"):
            return _ok({
                "matched": False,
                "status": "unmatched_no_road_data",
                "reason": "No SRAMS road-segment dataset is available for matching.",
                "distance_m": None,
                "segment": None,
            })
        match = match_report_to_segment(
            session,
            session.get_bind().dialect.name,
            latitude=lat,
            longitude=lon,
            search_radius_m=max_distance,
            max_match_distance_m=max_distance,
            candidate_filter=lambda candidate: _segment_accessible_for_staff(session, candidate, allowed_ids),
        )
        segment_id = match.get("segment_id")
        if not segment_id:
            return _ok({"matched": False, "status": match.get("status"), "distance_m": match.get("distance_m"), "segment": None})
        seg = session.get(RoadSegment, str(segment_id), options=road_segment_load_options(session))
        if seg is None or not _segment_accessible_for_staff(session, seg, allowed_ids):
            return _ok({"matched": False, "status": "unmatched_out_of_scope", "distance_m": None, "segment": None})
        parent_road_id = safe_segment_road_id(seg)
        corridor = None
        if has_road_corridor_schema(session):
            if not parent_road_id:
                return _ok({
                    "matched": False,
                    "status": "unmatched_missing_parent_road",
                    "distance_m": match.get("distance_m"),
                    "segment_id": seg.segment_id,
                    "road_id": None,
                    "segment": None,
                    "reason": "Matched road segment is missing its parent Road ID.",
                })
            corridor = session.get(RoadCorridor, parent_road_id)
            if corridor is None:
                return _ok({
                    "matched": False,
                    "status": "unmatched_missing_parent_road",
                    "distance_m": match.get("distance_m"),
                    "segment_id": seg.segment_id,
                    "road_id": None,
                    "segment": None,
                    "reason": "Matched road segment references a missing parent corridor.",
                })

        region_id = seg.municipality_region_id or seg.subdistrict_region_id or seg.district_region_id or seg.state_region_id
        region = session.get(AdminRegion, region_id) if region_id else None
        meta = session.get(RoadWayMetadata, int(seg.primary_osm_way_id)) if seg.primary_osm_way_id else None
        return _ok({
            "matched": True,
            "status": "matched",
            "location_match_status": "matched",
            "distance_m": match.get("distance_m"),
            "match_distance_m": match.get("distance_m"),
            "segment_id": seg.segment_id,
            "segment": _segment_geojson_feature(seg),
            "road_name": (
                (meta.name if meta and meta.name else None)
                or (corridor.road_name if corridor else None)
                or seg.road_name
                or seg.road_ref
                or "Unnamed verified road"
            ),
            "road_id": corridor.road_id if corridor else parent_road_id,
            "road_code": corridor.road_code if corridor else None,
            "road_ref": seg.road_ref,
            "road_type": (corridor.road_type if corridor and corridor.road_type else None) or seg.highway,
            "latitude": lat,
            "longitude": lon,
            "region_name": region.name if region else None,
            "region_id": region.region_id if region else None,
        })


def _extract_authorized_region_ids(principal: Dict[str, object]) -> List[str]:
    gis_scope = principal.get("gis_scope")
    source = gis_scope if isinstance(gis_scope, dict) else principal
    return [str(r) for r in (source.get("authorized_region_ids") or []) if r]


def _corridor_region_filter(allowed_region_ids: List[str]):
    return or_(
        RoadCorridor.region_id.in_(allowed_region_ids),
        RoadCorridor.country_region_id.in_(allowed_region_ids),
        RoadCorridor.state_region_id.in_(allowed_region_ids),
        RoadCorridor.district_region_id.in_(allowed_region_ids),
        RoadCorridor.subdistrict_region_id.in_(allowed_region_ids),
        RoadCorridor.municipality_region_id.in_(allowed_region_ids),
    )


def _segment_in_authorized_or_inherited_region(allowed_region_ids: List[str]):
    return or_(
        RoadSegment.country_region_id.in_(allowed_region_ids),
        RoadSegment.state_region_id.in_(allowed_region_ids),
        RoadSegment.district_region_id.in_(allowed_region_ids),
        RoadSegment.subdistrict_region_id.in_(allowed_region_ids),
        RoadSegment.municipality_region_id.in_(allowed_region_ids),
        (
            RoadSegment.country_region_id.is_(None)
            & RoadSegment.state_region_id.is_(None)
            & RoadSegment.district_region_id.is_(None)
            & RoadSegment.subdistrict_region_id.is_(None)
            & RoadSegment.municipality_region_id.is_(None)
        ),
    )


def _corridor_in_authorized_regions(corridor: RoadCorridor, allowed_region_ids: List[str]) -> bool:
    if not allowed_region_ids:
        return False
    allowed = set(allowed_region_ids)
    return any(
        rid in allowed
        for rid in (
            corridor.region_id,
            corridor.country_region_id,
            corridor.state_region_id,
            corridor.district_region_id,
            corridor.subdistrict_region_id,
            corridor.municipality_region_id,
        )
        if rid
    )


def _empty_corridor_summary() -> Dict[str, object]:
    return {
        "segment_count": 0,
        "total_length_m": 0.0,
        "condition_summary": {"green": 0, "yellow": 0, "red": 0, "grey": 0},
        "priority_summary": {"critical": 0, "high": 0, "medium": 0, "low": 0, "unassessed": 0},
        "total_reports": 0,
        "assessed_segment_count": 0,
    }


def _build_corridor_summary_map(
    session,
    road_ids: List[str],
    allowed_region_ids: Optional[List[str]] = None,
) -> Dict[str, Dict[str, object]]:
    if not road_ids:
        return {}
    stmt = (
        select(
            RoadSegment.road_id,
            func.count(),
            func.coalesce(func.sum(RoadSegment.segment_length_m), 0.0),
            func.coalesce(func.sum(case((RoadSegment.condition == "green", 1), else_=0)), 0),
            func.coalesce(func.sum(case((RoadSegment.condition == "yellow", 1), else_=0)), 0),
            func.coalesce(func.sum(case((RoadSegment.condition == "red", 1), else_=0)), 0),
            func.coalesce(func.sum(case((RoadSegment.condition == "grey", 1), else_=0)), 0),
            func.coalesce(func.sum(case((RoadSegment.maintenance_priority == "critical", 1), else_=0)), 0),
            func.coalesce(func.sum(case((RoadSegment.maintenance_priority == "high", 1), else_=0)), 0),
            func.coalesce(func.sum(case((RoadSegment.maintenance_priority == "medium", 1), else_=0)), 0),
            func.coalesce(func.sum(case((RoadSegment.maintenance_priority == "low", 1), else_=0)), 0),
            func.coalesce(func.sum(case((RoadSegment.maintenance_priority == "unassessed", 1), else_=0)), 0),
            func.coalesce(func.sum(RoadSegment.report_count), 0),
            func.coalesce(
                func.sum(case((RoadSegment.assessment_status != "unverified", 1), else_=0)), 0
            ),
        )
        .where(
            RoadSegment.road_id.in_(road_ids),
            RoadSegment.active.is_(True),
        )
        .group_by(RoadSegment.road_id)
    )
    if allowed_region_ids is not None:
        stmt = stmt.where(_segment_in_authorized_or_inherited_region(allowed_region_ids))

    summaries: Dict[str, Dict[str, object]] = {rid: _empty_corridor_summary() for rid in road_ids}
    for row in session.execute(stmt).all():
        rid = row[0]
        if not rid:
            continue
        summaries[str(rid)] = {
            "segment_count": int(row[1] or 0),
            "total_length_m": round(float(row[2] or 0.0), 2),
            "condition_summary": {
                "green": int(row[3] or 0),
                "yellow": int(row[4] or 0),
                "red": int(row[5] or 0),
                "grey": int(row[6] or 0),
            },
            "priority_summary": {
                "critical": int(row[7] or 0),
                "high": int(row[8] or 0),
                "medium": int(row[9] or 0),
                "low": int(row[10] or 0),
                "unassessed": int(row[11] or 0),
            },
            "total_reports": int(row[12] or 0),
            "assessed_segment_count": int(row[13] or 0),
        }
    return summaries


def _serialize_corridor(
    corridor: RoadCorridor,
    summary: Optional[Dict[str, object]] = None,
    include_geometry: bool = False,
) -> Dict[str, object]:
    payload: Dict[str, object] = {
        "entity_type": "parent_road",
        "road_id": corridor.road_id,
        "road_code": corridor.road_code,
        "road_name": corridor.road_name,
        "road_name_mr": corridor.road_name_mr,
        "road_name_gu": corridor.road_name_gu,
        "road_type": corridor.road_type,
        "source_system": corridor.source_system,
        "external_road_id": corridor.external_road_id,
        "region_id": corridor.region_id,
        "country_region_id": corridor.country_region_id,
        "state_region_id": corridor.state_region_id,
        "district_region_id": corridor.district_region_id,
        "subdistrict_region_id": corridor.subdistrict_region_id,
        "municipality_region_id": corridor.municipality_region_id,
        "bbox": (
            [corridor.min_lon, corridor.min_lat, corridor.max_lon, corridor.max_lat]
            if None not in (corridor.min_lon, corridor.min_lat, corridor.max_lon, corridor.max_lat)
            else None
        ),
        "active": bool(corridor.active),
        "created_at": corridor.created_at.isoformat() if corridor.created_at else None,
        "updated_at": corridor.updated_at.isoformat() if corridor.updated_at else None,
        "summary": summary if summary is not None else _empty_corridor_summary(),
    }
    if include_geometry and corridor.geometry:
        try:
            payload["geometry"] = mapping(shapely_wkt.loads(corridor.geometry))
        except Exception:
            payload["geometry"] = None
    return payload


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _clean_search_query(raw_q: str) -> str:
    text_val = unicodedata.normalize("NFKC", str(raw_q or "")).strip()
    return re.sub(r"\s+", " ", text_val)


def _score_corridor_match(corridor: RoadCorridor, query_norm: str, query_raw: str) -> int:
    if not query_norm:
        return 0
    code_norm = (corridor.road_code or "").strip().lower()
    name_norm = normalize_text(corridor.road_name)
    mr_norm = unicodedata.normalize("NFKC", (corridor.road_name_mr or "").strip()).lower()
    gu_norm = unicodedata.normalize("NFKC", (corridor.road_name_gu or "").strip()).lower()
    q_lower = query_raw.lower()

    if code_norm == q_lower:
        return 120
    if name_norm == query_norm or mr_norm == q_lower or gu_norm == q_lower:
        return 110
    if code_norm.startswith(q_lower):
        return 95
    if name_norm.startswith(query_norm) or mr_norm.startswith(q_lower) or gu_norm.startswith(q_lower):
        return 90
    if query_norm in name_norm or q_lower in code_norm or q_lower in mr_norm or q_lower in gu_norm:
        return 75
    return 50


@bp.get("/roads")
def list_or_search_parent_roads():
    """List and search parent roads (`RoadCorridor`) strictly scoped to department's GIS jurisdiction."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    try:
        principal = _require_staff_principal(("administration", "civil_engineer"))
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    allowed_region_ids = _extract_authorized_region_ids(principal)
    raw_q = request.args.get("q", "")
    q = _clean_search_query(raw_q)
    if len(q) > 200:
        return _err(400, "INVALID_QUERY", "Search query must be 200 characters or fewer.")

    road_type = request.args.get("road_type", "").strip().lower()
    raw_bbox = request.args.get("bbox", "").strip()
    include_geom = request.args.get("include_geometry", "0") == "1"

    try:
        limit = min(max(int(request.args.get("limit", "25")), 1), 100)
        offset = max(int(request.args.get("offset", "0")), 0)
    except ValueError:
        return _err(400, "INVALID_PAGINATION", "Invalid limit or offset.")

    bbox_tuple = None
    if raw_bbox:
        try:
            bbox_tuple = _parse_bbox(raw_bbox)
        except ValueError as exc:
            return _err(400, "INVALID_BBOX", str(exc))

    if not allowed_region_ids:
        return _ok(
            {
                "items": [],
                "total": 0,
                "limit": limit,
                "offset": offset,
                "search_status": "jurisdiction_unmapped_in_gis",
                "authorized_jurisdiction": principal.get("governing_body_name"),
                "authorized_region_ids": [],
            }
        )

    with db.session() as session:
        if not sa_inspect(session.get_bind()).has_table("road_corridors"):
            return _ok(
                {
                    "items": [],
                    "total": 0,
                    "limit": limit,
                    "offset": offset,
                    "search_status": "no_imported_roads",
                    "authorized_jurisdiction": principal.get("governing_body_name"),
                    "authorized_region_ids": allowed_region_ids,
                }
            )

        base_filters = [
            RoadCorridor.active.is_(True),
            _corridor_region_filter(allowed_region_ids),
        ]
        if road_type:
            types = [t.strip().lower() for t in road_type.split(",") if t.strip()]
            if types:
                base_filters.append(func.lower(RoadCorridor.road_type).in_(types))
        if bbox_tuple is not None:
            min_lon, min_lat, max_lon, max_lat = bbox_tuple
            base_filters.extend(
                [
                    RoadCorridor.max_lon >= min_lon,
                    RoadCorridor.min_lon <= max_lon,
                    RoadCorridor.max_lat >= min_lat,
                    RoadCorridor.min_lat <= max_lat,
                ]
            )

        filters = list(base_filters)
        intent = parse_query_intent(q) if q else None
        if q and intent is not None:
            matched_ext_ids: List[str] = []
            if sa_inspect(session.get_bind()).has_table("road_way_metadata"):
                meta_ors = []
                for term in list(dict.fromkeys([q] + list(intent["all_terms"])))[:16]:
                    pat = f"%{_escape_like(term)}%"
                    meta_ors.append(RoadWayMetadata.search_text.ilike(pat, escape="\\"))
                    meta_ors.append(RoadWayMetadata.normalized_refs.ilike(pat, escape="\\"))
                tokens = list(intent["tokens"])
                if len(tokens) >= 2:
                    meta_ors.append(
                        and_(
                            *[
                                RoadWayMetadata.search_text.ilike(
                                    f"%{_escape_like(tok)}%", escape="\\"
                                )
                                for tok in tokens
                            ]
                        )
                    )
                if meta_ors:
                    wids = (
                        session.execute(select(RoadWayMetadata.osm_way_id).where(or_(*meta_ors)).limit(500))
                        .scalars()
                        .all()
                    )
                    matched_ext_ids = [str(wid) for wid in wids]

            search_ors = []
            search_terms = list(dict.fromkeys([q] + list(intent["all_terms"])))[:16]
            for term in search_terms:
                pat = f"%{_escape_like(term)}%"
                search_ors.extend(
                    [
                        RoadCorridor.road_name.ilike(pat, escape="\\"),
                        RoadCorridor.road_name_mr.ilike(pat, escape="\\"),
                        RoadCorridor.road_name_gu.ilike(pat, escape="\\"),
                        RoadCorridor.road_code.ilike(pat, escape="\\"),
                    ]
                )
            tokens = list(intent["tokens"])
            if len(tokens) >= 2:
                search_ors.append(
                    and_(
                        *[
                            or_(
                                RoadCorridor.road_name.ilike(f"%{_escape_like(tok)}%", escape="\\"),
                                RoadCorridor.road_code.ilike(f"%{_escape_like(tok)}%", escape="\\"),
                            )
                            for tok in tokens
                        ]
                    )
                )
            if matched_ext_ids:
                search_ors.append(
                    and_(
                        RoadCorridor.source_system == "osm",
                        RoadCorridor.external_road_id.in_(matched_ext_ids),
                    )
                )
            filters.append(or_(*search_ors))

        total = int(
            session.scalar(select(func.count()).select_from(RoadCorridor).where(*filters)) or 0
        )
        stmt = select(RoadCorridor).where(*filters).order_by(
            RoadCorridor.road_name.asc(), RoadCorridor.road_code.asc()
        )
        if not include_geom:
            stmt = stmt.options(defer(RoadCorridor.geometry))

        if q and intent is not None and total > 0:
            candidates = session.execute(stmt.limit(max(250, offset + limit))).scalars().all()
            q_norm = str(intent.get("norm") or normalize_text(q))
            candidates.sort(
                key=lambda c: (
                    -_score_corridor_match(c, q_norm, q),
                    (c.road_name or "").lower(),
                    (c.road_code or "").lower(),
                )
            )
            rows = candidates[offset : offset + limit]
        else:
            rows = session.execute(stmt.limit(limit).offset(offset)).scalars().all()

        summary_map = _build_corridor_summary_map(
            session, [r.road_id for r in rows], allowed_region_ids=allowed_region_ids
        )
        items = [
            _serialize_corridor(
                r,
                summary=summary_map.get(r.road_id),
                include_geometry=include_geom,
            )
            for r in rows
        ]

        if total > 0:
            search_status = "matches_found"
        elif q:
            has_any_in_dept = session.scalar(
                select(RoadCorridor.road_id).where(*base_filters).limit(1)
            )
            search_status = "no_matches" if has_any_in_dept else "no_imported_roads"
        else:
            search_status = "no_imported_roads"

    return _ok(
        {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
            "search_status": search_status,
            "authorized_jurisdiction": principal.get("governing_body_name"),
            "authorized_region_ids": allowed_region_ids,
        }
    )


@bp.get("/roads/<road_id>")
def get_parent_road_detail(road_id: str):
    """Retrieve a parent road, its summary stats, and its associated segments (department-isolated)."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    clean_road_id = str(road_id or "").strip()
    if not clean_road_id or len(clean_road_id) > 64:
        return _err(400, "INVALID_ROAD_ID", "Invalid parent road identifier.")

    try:
        principal = _require_staff_principal(("administration", "civil_engineer"))
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    allowed_region_ids = _extract_authorized_region_ids(principal)

    with db.session() as session:
        if not sa_inspect(session.get_bind()).has_table("road_corridors"):
            return _err(404, "ROAD_NOT_FOUND", "Parent road not found.")
        corridor = session.get(RoadCorridor, clean_road_id)
        if corridor is None or not corridor.active:
            return _err(404, "ROAD_NOT_FOUND", "Parent road not found.")
        if not _corridor_in_authorized_regions(corridor, allowed_region_ids):
            return _err(
                403,
                "FORBIDDEN",
                "Requested road is outside your department's GIS jurisdiction.",
            )

        segs = (
            session.execute(
                select(RoadSegment)
                .where(
                    RoadSegment.road_id == clean_road_id,
                    RoadSegment.active.is_(True),
                    _segment_in_authorized_or_inherited_region(allowed_region_ids),
                )
                .order_by(RoadSegment.segment_key.asc(), RoadSegment.segment_id.asc())
            )
            .scalars()
            .all()
        )
        summary = _build_corridor_summary_map(
            session, [clean_road_id], allowed_region_ids=allowed_region_ids
        ).get(clean_road_id, _empty_corridor_summary())
        road_payload = _serialize_corridor(corridor, summary=summary, include_geometry=True)
        if road_payload.get("bbox") is None and segs:
            road_payload["bbox"] = [
                min(float(s.min_lon) for s in segs),
                min(float(s.min_lat) for s in segs),
                max(float(s.max_lon) for s in segs),
                max(float(s.max_lat) for s in segs),
            ]
        features = [_segment_geojson_feature(s) for s in segs]

    return _ok(
        {
            "road": road_payload,
            "summary": summary,
            "segments": {
                "type": "FeatureCollection",
                "features": features,
            },
        }
    )


@bp.get("/roads/<road_id>/segments")
def list_parent_road_segments(road_id: str):
    """Retrieve segments belonging to a specific parent road (department-isolated)."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    clean_road_id = str(road_id or "").strip()
    if not clean_road_id or len(clean_road_id) > 64:
        return _err(400, "INVALID_ROAD_ID", "Invalid parent road identifier.")

    try:
        principal = _require_staff_principal(("administration", "civil_engineer"))
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    allowed_region_ids = _extract_authorized_region_ids(principal)
    try:
        limit = min(max(int(request.args.get("limit", "250")), 1), MAX_SEGMENT_LIMIT)
        offset = max(int(request.args.get("offset", "0")), 0)
    except ValueError:
        return _err(400, "INVALID_PAGINATION", "Invalid limit or offset.")

    with db.session() as session:
        if not sa_inspect(session.get_bind()).has_table("road_corridors"):
            return _err(404, "ROAD_NOT_FOUND", "Parent road not found.")
        corridor = session.get(RoadCorridor, clean_road_id)
        if corridor is None or not corridor.active:
            return _err(404, "ROAD_NOT_FOUND", "Parent road not found.")
        if not _corridor_in_authorized_regions(corridor, allowed_region_ids):
            return _err(
                403,
                "FORBIDDEN",
                "Requested road is outside your department's GIS jurisdiction.",
            )

        filters = [
            RoadSegment.road_id == clean_road_id,
            RoadSegment.active.is_(True),
            _segment_in_authorized_or_inherited_region(allowed_region_ids),
        ]
        total = int(
            session.scalar(select(func.count()).select_from(RoadSegment).where(*filters)) or 0
        )
        segs = (
            session.execute(
                select(RoadSegment)
                .where(*filters)
                .order_by(RoadSegment.segment_key.asc(), RoadSegment.segment_id.asc())
                .limit(limit)
                .offset(offset)
            )
            .scalars()
            .all()
        )
        features = [_segment_geojson_feature(s) for s in segs]
        road_code = corridor.road_code
        road_name = corridor.road_name

    return _ok(
        {
            "road_id": clean_road_id,
            "road_code": road_code,
            "road_name": road_name,
            "type": "FeatureCollection",
            "features": features,
            "total": total,
            "limit": limit,
            "offset": offset,
        }
    )


def _segment_accessible_for_staff(session, seg: RoadSegment, allowed_region_ids: List[str]) -> bool:
    if _segment_in_authorized_regions(seg, allowed_region_ids):
        return True
    has_any_region = any(
        (
            seg.country_region_id,
            seg.state_region_id,
            seg.district_region_id,
            seg.subdistrict_region_id,
            seg.municipality_region_id,
        )
    )
    seg_road_id = safe_segment_road_id(seg)
    if not has_any_region and seg_road_id and sa_inspect(session.get_bind()).has_table("road_corridors"):
        parent_corridor = session.get(RoadCorridor, seg_road_id)
        if parent_corridor is not None:
            return _corridor_in_authorized_regions(parent_corridor, allowed_region_ids)
    return False


@bp.get("/road-segments/<segment_id>")
def get_road_segment_detail(segment_id: str):
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    try:
        principal = _resolve_staff_principal_from_request(optional=True)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    with db.session() as session:
        seg = session.get(RoadSegment, segment_id, options=road_segment_load_options(session))
        if seg is None:
            return _err(404, "SEGMENT_NOT_FOUND", "Road segment not found.")
        if principal is not None:
            allowed_region_ids = _extract_authorized_region_ids(principal)
            if not _segment_accessible_for_staff(session, seg, allowed_region_ids):
                return _err(
                    403,
                    "FORBIDDEN",
                    "Requested road segment is outside your department's GIS jurisdiction.",
                )

        reg_ids = [
            rid
            for rid in (
                seg.country_region_id,
                seg.state_region_id,
                seg.district_region_id,
                seg.subdistrict_region_id,
                seg.municipality_region_id,
            )
            if rid
        ]
        regions_map: Dict[str, str] = {}
        region_statuses: Dict[str, str] = {}
        if reg_ids:
            for r_id, r_name, r_act in session.execute(
                select(
                    AdminRegion.region_id,
                    AdminRegion.name,
                    AdminRegion.activation_status,
                ).where(AdminRegion.region_id.in_(reg_ids))
            ).all():
                regions_map[r_id] = r_name
                region_statuses[r_id] = str(r_act or "inactive").lower()

        assessments = (
            session.execute(
                select(RoadAssessment)
                .where(RoadAssessment.segment_id == segment_id)
                .order_by(RoadAssessment.assessed_at.desc())
                .limit(20)
            )
            .scalars()
            .all()
        )
        sources = (
            session.execute(
                select(RoadSegmentSource).where(RoadSegmentSource.segment_id == segment_id)
            )
            .scalars()
            .all()
        )
        maint_actions = []
        if sa_inspect(session.get_bind()).has_table("road_maintenance_actions"):
            maint_actions = (
                session.execute(
                    select(RoadMaintenanceAction)
                    .where(RoadMaintenanceAction.segment_id == segment_id)
                    .order_by(RoadMaintenanceAction.created_at.desc())
                    .limit(20)
                )
                .scalars()
                .all()
            )
        way_meta = None
        if sa_inspect(session.get_bind()).has_table("road_way_metadata"):
            way_meta = session.get(RoadWayMetadata, int(seg.primary_osm_way_id))

        juris_rid = (
            seg.municipality_region_id
            or seg.subdistrict_region_id
            or seg.district_region_id
            or seg.state_region_id
            or seg.country_region_id
        )
        jurisdiction_status = region_statuses.get(juris_rid or "", "inactive")
        jurisdiction_active = jurisdiction_status == "active"
        assessment_available = (
            str(seg.assessment_status or "unverified").lower() != "unverified"
            or seg.last_assessed_at is not None
            or bool(assessments)
        )

        seg_road_id = safe_segment_road_id(seg)
        parent_road_payload = None
        if seg_road_id and sa_inspect(session.get_bind()).has_table("road_corridors"):
            parent_corridor = session.get(RoadCorridor, seg_road_id)
            if parent_corridor is not None:
                parent_summary = _build_corridor_summary_map(
                    session, [parent_corridor.road_id]
                ).get(parent_corridor.road_id)
                parent_road_payload = _serialize_corridor(
                    parent_corridor, summary=parent_summary, include_geometry=False
                )

        rhi_payload = compute_segment_rhi_breakdown(
            session, seg, maintenance_actions=maint_actions
        )

        feature = _segment_geojson_feature(seg)
        feature["properties"].update(
            {
                "road_id": seg_road_id,
                "rhi_score": rhi_payload["rhi_score"],
                "rhi_grade": rhi_payload["rhi_grade"],
                "evidence_classification": rhi_payload["evidence_classification"],
                "road_code": parent_road_payload["road_code"] if parent_road_payload else None,
                "parent_road_name": parent_road_payload["road_name"] if parent_road_payload else None,
                "country_name": regions_map.get(seg.country_region_id or ""),
                "state_name": regions_map.get(seg.state_region_id or ""),
                "district_name": regions_map.get(seg.district_region_id or ""),
                "subdistrict_name": regions_map.get(seg.subdistrict_region_id or ""),
                "municipality_name": regions_map.get(seg.municipality_region_id or ""),
                "jurisdiction_active": jurisdiction_active,
                "jurisdiction_status": jurisdiction_status,
                "srams_intelligence_available": jurisdiction_active,
                "assessment_available": assessment_available,
                "name_en": way_meta.name_en if way_meta else None,
                "name_mr": way_meta.name_mr if way_meta else None,
                "alt_name": way_meta.alt_name if way_meta else None,
                "alt_name_mr": way_meta.alt_name_mr if way_meta else None,
                "official_name": way_meta.official_name if way_meta else None,
                "short_name": way_meta.short_name if way_meta else None,
                "loc_name": way_meta.loc_name if way_meta else None,
                "old_name": way_meta.old_name if way_meta else None,
                "ref_old": way_meta.ref_old if way_meta else None,
                "int_ref": way_meta.int_ref if way_meta else None,
                "normalized_refs": way_meta.normalized_refs if way_meta else None,
                "last_assessed_at": seg.last_assessed_at.isoformat() if seg.last_assessed_at else None,
                "geometry_version": seg.geometry_version,
                "active": seg.active,
            }
        )
        return _ok(
            {
                "segment": feature,
                "parent_road": parent_road_payload,
                "jurisdiction_active": jurisdiction_active,
                "jurisdiction_status": jurisdiction_status,
                "srams_intelligence_available": jurisdiction_active,
                "assessment_available": assessment_available,
                "rhi": rhi_payload,
                "assessments": [
                    {
                        "assessment_id": a.assessment_id,
                        "condition": a.condition,
                        "assessment_status": a.assessment_status,
                        "evidence_count": a.evidence_count,
                        "unique_damage_count": a.unique_damage_count,
                        "priority_score": a.priority_score,
                        "maintenance_priority": a.maintenance_priority,
                        "algorithm_version": a.algorithm_version,
                        "assessed_at": a.assessed_at.isoformat(),
                    }
                    for a in assessments
                ],
                "sources": [
                    {
                        "osm_way_id": src.osm_way_id,
                        "start_node_id": src.start_node_id,
                        "end_node_id": src.end_node_id,
                    }
                    for src in sources
                ],
                "maintenance_actions": [
                    {
                        "action_id": act.action_id,
                        "actor_role": act.actor_role,
                        "actor_id": act.actor_id,
                        "assigned_engineer_code": getattr(act, "assigned_engineer_code", None),
                        "scheduled_date": getattr(act, "scheduled_date", None),
                        "previous_condition": act.previous_condition,
                        "new_condition": act.new_condition,
                        "previous_priority": act.previous_priority,
                        "new_priority": act.new_priority,
                        "work_status": act.work_status,
                        "inspection_notes": act.inspection_notes,
                        "evidence_privacy_status": getattr(act, "evidence_privacy_status", None),
                        "evidence_redacted_key": (
                            getattr(act, "evidence_redacted_key", None)
                            if getattr(act, "evidence_privacy_status", None) == "redacted"
                            else None
                        ),
                        "created_at": act.created_at.isoformat() if act.created_at else None,
                    }
                    for act in maint_actions
                ],
            }
        )


@bp.get("/road-segments/<segment_id>/reports")
def list_segment_reports(segment_id: str):
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    try:
        limit = min(max(int(request.args.get("limit", "25")), 1), 100)
        offset = max(int(request.args.get("offset", "0")), 0)
    except ValueError:
        return _err(400, "INVALID_PAGINATION", "Invalid limit or offset.")

    try:
        principal = _resolve_staff_principal_from_request(optional=True)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    with db.session() as session:
        seg = session.get(RoadSegment, segment_id, options=road_segment_load_options(session))
        if seg is None:
            return _err(404, "SEGMENT_NOT_FOUND", "Road segment not found.")
        if principal is not None:
            allowed_region_ids = _extract_authorized_region_ids(principal)
            if not _segment_accessible_for_staff(session, seg, allowed_region_ids):
                return _err(
                    403,
                    "FORBIDDEN",
                    "Requested road segment is outside your department's GIS jurisdiction.",
                )
        rows = (
            session.execute(
                select(CitizenReport)
                .where(CitizenReport.segment_id == segment_id)
                .order_by(CitizenReport.submitted_at.desc())
                .limit(limit)
                .offset(offset)
            )
            .scalars()
            .all()
        )
        rep_ids = [r.report_id for r in rows]
        priv_by_rep: Dict[str, ImagePrivacyRecord] = {}
        issue_by_rep: Dict[str, str] = {}
        ai_by_rep: Dict[str, List[Dict[str, object]]] = {}
        if rep_ids:
            for pr in session.execute(
                select(ImagePrivacyRecord).where(ImagePrivacyRecord.report_id.in_(rep_ids))
            ).scalars():
                priv_by_rep[pr.report_id] = pr
            for det in session.execute(
                select(AiDetectionResult)
                .where(AiDetectionResult.report_id.in_(rep_ids))
                .order_by(AiDetectionResult.confidence.desc())
            ).scalars():
                if det.model_version == "citizen_issue_tag":
                    issue_by_rep[det.report_id] = det.damage_type
                else:
                    ai_by_rep.setdefault(det.report_id, []).append(_serialize_ai_detection(det))
        items = [
            {
                "report_id": r.report_id,
                "latitude": r.latitude,
                "longitude": r.longitude,
                "location_accuracy_m": r.location_accuracy_m,
                "matching_status": r.matching_status,
                "processing_status": r.processing_status,
                "privacy_status": r.privacy_status,
                "faces_detected": int(priv_by_rep[r.report_id].faces_detected)
                if r.report_id in priv_by_rep
                else 0,
                "plates_detected": int(priv_by_rep[r.report_id].plates_detected)
                if r.report_id in priv_by_rep
                else 0,
                "issue_type": issue_by_rep.get(r.report_id),
                "ai_detections": ai_by_rep.get(r.report_id, []),
                "description": r.description,
                "processed_image_storage_key": (
                    r.processed_image_storage_key if r.privacy_status == "redacted" else None
                ),
                "duplicate_group_id": r.duplicate_group_id,
                "duplicate_of_report_id": r.duplicate_of_report_id,
                "submitted_at": r.submitted_at.isoformat(),
                "captured_at": r.captured_at.isoformat() if r.captured_at else None,
            }
            for r in rows
        ]
    return _ok({"segment_id": segment_id, "items": items, "limit": limit, "offset": offset})


# ------------------------------------------------------------------ Regional Coverage, Summary & Vector Tiles


@bp.get("/gis/coverage")
def gis_coverage():
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    raw_bbox = request.args.get("bbox", "").strip()
    include_geom = request.args.get("include_geometry", "0") == "1"

    viewport_box = None
    if raw_bbox:
        try:
            min_lon, min_lat, max_lon, max_lat = _parse_bbox(raw_bbox)
            viewport_box = box(min_lon, min_lat, max_lon, max_lat)
        except ValueError as exc:
            return _err(400, "INVALID_BBOX", str(exc))

    with db.session() as session:
        cached_entries = get_active_coverage_entries(session)
        active_regions: List[Dict[str, object]] = []
        vbounds = viewport_box.bounds if viewport_box is not None else None

        for entry in cached_entries:
            if vbounds is not None:
                minx, miny, maxx, maxy = entry["bounds"]
                if (
                    maxx < vbounds[0]
                    or minx > vbounds[2]
                    or maxy < vbounds[1]
                    or miny > vbounds[3]
                    or not entry["prep_geom"].intersects(viewport_box)
                ):
                    continue
            item = dict(entry["payload"])
            if include_geom:
                item["geometry"] = entry["geometry_geojson"]
            active_regions.append(item)

        return _ok(
            {
                "active_regions": active_regions,
                "viewport_in_coverage": len(active_regions) > 0,
                "total_active_regions": len(cached_entries),
            }
        )


@bp.get("/gis/national-overview")
def gis_national_overview():
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")
    with db.session() as session:
        overview = build_national_overview(session)
    return _ok(overview)


@bp.get("/gis/summary")
def gis_summary():
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    region_id = request.args.get("region_id", "").strip()
    state_id = request.args.get("state_id", "").strip()
    district_id = request.args.get("district_id", "").strip()
    raw_bbox = request.args.get("bbox", "").strip()

    bbox_tuple = None
    if raw_bbox:
        try:
            bbox_tuple = _parse_bbox(raw_bbox)
        except ValueError as exc:
            return _err(400, "INVALID_BBOX", str(exc))

    try:
        principal = _resolve_staff_principal_from_request(optional=True)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)
    authorized_region_ids: Optional[List[str]] = None
    if principal is not None:
        authorized_region_ids = _extract_authorized_region_ids(principal)
        if region_id and region_id not in authorized_region_ids:
            return _err(403, "FORBIDDEN", "Requested region is outside your department's GIS jurisdiction.")
        if not authorized_region_ids:
            return _ok(
                {
                    "total_segments": 0,
                    "total_road_length_km": 0.0,
                    "assessed_segments": 0,
                    "unverified_segments": 0,
                    "green_segments": 0,
                    "yellow_segments": 0,
                    "red_segments": 0,
                    "high_priority_segments": 0,
                    "total_reports": 0,
                }
            )

    with db.session() as session:
        if authorized_region_ids is None and not any((region_id, state_id, district_id, bbox_tuple is not None)):
            return _ok(get_cached_global_summary(session))
        dialect_name = session.get_bind().dialect.name
        base_filters = [RoadSegment.active.is_(True), RoadSegment.network_layer == "motorable"]
        if authorized_region_ids is not None:
            base_filters.append(
                or_(
                    RoadSegment.country_region_id.in_(authorized_region_ids),
                    RoadSegment.state_region_id.in_(authorized_region_ids),
                    RoadSegment.district_region_id.in_(authorized_region_ids),
                    RoadSegment.subdistrict_region_id.in_(authorized_region_ids),
                    RoadSegment.municipality_region_id.in_(authorized_region_ids),
                )
            )
        if state_id:
            base_filters.append(RoadSegment.state_region_id == state_id)
        if district_id:
            base_filters.append(RoadSegment.district_region_id == district_id)
        if region_id:
            base_filters.append(
                or_(
                    RoadSegment.country_region_id == region_id,
                    RoadSegment.state_region_id == region_id,
                    RoadSegment.district_region_id == region_id,
                    RoadSegment.subdistrict_region_id == region_id,
                    RoadSegment.municipality_region_id == region_id,
                )
            )
        if bbox_tuple is not None:
            base_filters.append(bbox_filter_clause(RoadSegment, *bbox_tuple, dialect_name))

        row = session.execute(
            select(
                func.count(),
                func.coalesce(func.sum(RoadSegment.segment_length_m), 0.0),
                func.coalesce(func.sum(case((RoadSegment.condition == "green", 1), else_=0)), 0),
                func.coalesce(func.sum(case((RoadSegment.condition == "yellow", 1), else_=0)), 0),
                func.coalesce(func.sum(case((RoadSegment.condition == "red", 1), else_=0)), 0),
                func.coalesce(func.sum(case((RoadSegment.condition == "grey", 1), else_=0)), 0),
                func.coalesce(
                    func.sum(
                        case((RoadSegment.maintenance_priority.in_(("high", "critical")), 1), else_=0)
                    ),
                    0,
                ),
                func.coalesce(func.sum(RoadSegment.report_count), 0),
            ).where(*base_filters)
        ).one()

        total_segments = int(row[0] or 0)
        total_len_m = float(row[1] or 0.0)
        green_count = int(row[2] or 0)
        yellow_count = int(row[3] or 0)
        red_count = int(row[4] or 0)
        grey_count = int(row[5] or 0)
        assessed_count = green_count + yellow_count + red_count
        high_prio = int(row[6] or 0)
        total_reports = int(row[7] or 0)

    return _ok(
        {
            "total_segments": total_segments,
            "total_road_length_km": round(total_len_m / 1000.0, 3),
            "assessed_segments": assessed_count,
            "unverified_segments": grey_count,
            "green_segments": green_count,
            "yellow_segments": yellow_count,
            "red_segments": red_count,
            "high_priority_segments": high_prio,
            "total_reports": total_reports,
        }
    )


@bp.get("/gis/tiles/<int:z>/<int:x>/<int:y>.mvt")
def get_vector_tile(z: int, x: int, y: int):
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    try:
        validate_tile_coords(z, x, y)
    except ValueError as exc:
        return _err(400, "INVALID_TILE_COORDS", str(exc))

    condition_filter = request.args.get("condition", "").strip() or None
    highway_filter = request.args.get("highway", "").strip() or None
    priority_filter = request.args.get("priority", "").strip() or None
    network_layer = request.args.get("network_layer", "motorable").strip().lower()
    cfg = current_app.extensions["srams"]["config"]

    try:
        principal = _resolve_staff_principal_from_request(optional=True)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)
    allowed_region_ids: Optional[List[str]] = None
    if principal is not None:
        allowed_region_ids = _extract_authorized_region_ids(principal)
        if not allowed_region_ids:
            resp = Response(b"", status=200, mimetype="application/vnd.mapbox-vector-tile")
            resp.headers["Cache-Control"] = "no-store"
            return resp

    with db.session() as session:
        dialect_name = session.get_bind().dialect.name
        payload = generate_vector_tile(
            session=session,
            dialect_name=dialect_name,
            z=z,
            x=x,
            y=y,
            condition_filter=condition_filter,
            highway_filter=highway_filter,
            priority_filter=priority_filter,
            network_layer=network_layer,
            allowed_region_ids=allowed_region_ids,
        )

    resp = Response(payload, status=200, mimetype="application/vnd.mapbox-vector-tile")
    resp.headers["Cache-Control"] = (
        "private, no-store" if allowed_region_ids is not None else f"public, max-age={cfg.gis_tile_cache_seconds}"
    )
    return resp


# ------------------------------------------------------------------ Citizen Reporting Foundation
@bp.post("/reports")
def create_citizen_report():
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    cfg = current_app.extensions["srams"]["config"]
    image_bytes: Optional[bytes] = None
    uploaded_images: List[Tuple[str, bytes]] = []
    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.form.to_dict()
        file_objs = (
            request.files.getlist("images")
            or request.files.getlist("photographs")
            or request.files.getlist("attachments")
            or request.files.getlist("image")
        )
        for idx, file_obj in enumerate(file_objs):
            if file_obj is None:
                continue
            raw = file_obj.read()
            if raw:
                fname = getattr(file_obj, "filename", None) or f"image_{idx + 1}.jpg"
                uploaded_images.append((fname, raw))
        if uploaded_images:
            image_bytes = uploaded_images[0][1]
    else:
        data = request.get_json(silent=True) or {}

    try:
        latitude = float(data["latitude"])
        longitude = float(data["longitude"])
    except (KeyError, TypeError, ValueError):
        return _err(400, "INVALID_COORDINATES", "Valid numeric latitude and longitude are required.")

    if not (math.isfinite(latitude) and math.isfinite(longitude)) or not (
        -90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0
    ):
        return _err(400, "INVALID_COORDINATES", "Latitude/longitude out of WGS84 bounds.")

    accuracy = None
    if data.get("location_accuracy_m") is not None and data.get("location_accuracy_m") != "":
        try:
            accuracy = float(data["location_accuracy_m"])
        except (TypeError, ValueError):
            return _err(400, "INVALID_ACCURACY", "Invalid location_accuracy_m.")
        if not math.isfinite(accuracy) or accuracy < 0.0:
            return _err(400, "INVALID_ACCURACY", "location_accuracy_m must be a non-negative finite number.")

    bearing = None
    if data.get("camera_bearing_deg") is not None and data.get("camera_bearing_deg") != "":
        try:
            bearing = float(data["camera_bearing_deg"])
        except (TypeError, ValueError):
            return _err(400, "INVALID_BEARING", "Invalid camera_bearing_deg.")
        if not math.isfinite(bearing):
            return _err(400, "INVALID_BEARING", "camera_bearing_deg must be finite.")

    captured_at = None
    if data.get("captured_at"):
        try:
            captured_at = datetime.fromisoformat(str(data["captured_at"]).replace("Z", "+00:00")).replace(
                tzinfo=None
            )
        except ValueError:
            return _err(400, "INVALID_TIMESTAMP", "Invalid captured_at ISO timestamp.")

    simulate_privacy_fail = str(data.get("simulate_privacy_failure", "")).lower() in {"1", "true"}
    issue_type = str(data.get("issue_type", "")).strip().lower()
    if issue_type and issue_type not in VALID_ISSUE_TYPES:
        return _err(400, "INVALID_ISSUE_TYPE", "Invalid issue_type category.")
    if any(len(raw) > cfg.max_image_upload_bytes for _, raw in uploaded_images):
        return _err(413, "IMAGE_TOO_LARGE", "Uploaded photograph exceeds 10 MB size limit.")
    detections_input = data.get("detections") if isinstance(data, dict) else None

    with db.session() as session:
        with session.begin():
            dialect_name = session.get_bind().dialect.name
            match = match_report_to_segment(
                session=session,
                dialect_name=dialect_name,
                latitude=latitude,
                longitude=longitude,
                location_accuracy_m=accuracy,
                camera_bearing_deg=bearing,
                max_accuracy_m=cfg.gis_gps_max_accuracy_m,
                max_match_distance_m=cfg.gis_gps_match_max_distance_m,
            )
            phash = compute_perceptual_digest(image_bytes)
            dup_group_id, dup_of_id = detect_duplicate_report(
                session=session,
                latitude=latitude,
                longitude=longitude,
                segment_id=match["segment_id"],
                captured_at=captured_at,
                perceptual_hash=phash,
                radius_m=cfg.gis_duplicate_radius_m,
            )

            report = CitizenReport(
                segment_id=match["segment_id"],
                latitude=latitude,
                longitude=longitude,
                location_accuracy_m=accuracy,
                camera_bearing_deg=bearing,
                captured_at=captured_at,
                perceptual_hash=phash,
                processing_status="received",
                matching_status=str(match["status"]),
                match_distance_m=match["distance_m"],
                duplicate_group_id=dup_group_id,
                duplicate_of_report_id=dup_of_id,
                description=str(data.get("description", "")).strip()[:2000] or None,
            )
            session.add(report)
            session.flush()

            priv_rec = process_image_privacy(
                session=session,
                report_id=report.report_id,
                storage_root=cfg.gis_privacy_storage_dir,
                image_bytes=image_bytes,
                simulate_failure=simulate_privacy_fail,
            )
            report.original_image_storage_key = priv_rec.original_key
            report.processed_image_storage_key = priv_rec.redacted_key
            report.privacy_status = priv_rec.status

            if issue_type:
                session.add(
                    AiDetectionResult(
                        report_id=report.report_id,
                        damage_type=issue_type,
                        severity="reported",
                        confidence=0.0,
                        bounding_box=None,
                        model_version="citizen_issue_tag",
                    )
                )

            ai_records: List[AiDetectionResult] = []
            per_image_results: List[Dict[str, object]] = []
            ai_status = "skipped_no_image"
            ai_backend: Optional[str] = None
            ai_model_version = "none"
            ai_inference_ms = 0.0

            if uploaded_images:
                if priv_rec.status == "failed":
                    ai_status = "skipped_privacy_failed"
                else:
                    for img_idx, (img_name, img_raw) in enumerate(uploaded_images):
                        ai_input = img_raw
                        img_loc = priv_rec.redacted_key or priv_rec.original_key
                        if img_idx == 0 and priv_rec.status == "redacted" and priv_rec.redacted_key:
                            redacted_candidate = os.path.join(
                                cfg.gis_privacy_storage_dir,
                                str(priv_rec.redacted_key).replace("\\", "/").lstrip("/"),
                            )
                            if os.path.isfile(redacted_candidate):
                                with open(redacted_candidate, "rb") as afh:
                                    ai_input = afh.read()
                        ai_out = detect_road_damage(
                            ai_input,
                            model_path=cfg.ai_damage_model_path,
                            enabled=cfg.ai_damage_enabled,
                            conf_threshold=cfg.ai_damage_confidence_threshold,
                            iou_threshold=cfg.ai_damage_iou_threshold,
                            class_thresholds=getattr(cfg, "ai_damage_class_thresholds", None),
                        )
                        if img_idx == 0 or ai_out.status == "completed":
                            ai_status = ai_out.status
                        if ai_out.backend:
                            ai_backend = ai_out.backend
                        if ai_out.model_version:
                            ai_model_version = ai_out.model_version
                        ai_inference_ms = round(ai_inference_ms + float(ai_out.inference_ms), 2)
                        if ai_out.status in {"completed", "no_damage_detected"}:
                            report.processing_status = "ai_processed"

                        img_recs: List[AiDetectionResult] = []
                        image_id = f"{report.report_id}:{img_idx + 1}"
                        for det in ai_out.detections:
                            rec = AiDetectionResult(
                                report_id=report.report_id,
                                attachment_id=image_id,
                                image_location=img_loc or img_name,
                                segment_id=report.segment_id,
                                latitude=latitude,
                                longitude=longitude,
                                damage_type=det.damage_type[:64],
                                class_id=int(det.class_id),
                                severity=det.severity[:32],
                                confidence=float(det.confidence),
                                bounding_box=det.to_bbox_json(),
                                area_percentage=round(float(det.area_percentage), 4),
                                extent=det.extent[:16],
                                severity_score=round(float(det.severity_score), 2),
                                model_version=ai_out.model_version[:32],
                            )
                            session.add(rec)
                            ai_records.append(rec)
                            img_recs.append(rec)
                        per_image_results.append(
                            {
                                "image_id": image_id,
                                "filename": img_name,
                                "ai_status": ai_out.status,
                                "image_width": ai_out.image_width,
                                "image_height": ai_out.image_height,
                                "inference_ms": round(float(ai_out.inference_ms), 2),
                                "detection_count": len(ai_out.detections),
                                "detections": [det.to_dict() for det in ai_out.detections],
                            }
                        )

            if isinstance(detections_input, list):
                for det in detections_input:
                    if not isinstance(det, dict):
                        continue
                    ext_rec = AiDetectionResult(
                        report_id=report.report_id,
                        damage_type=str(det.get("damage_type", "unknown"))[:64],
                        severity=str(det.get("severity", "moderate"))[:32],
                        confidence=float(det.get("confidence", 0.5)),
                        bounding_box=str(det.get("bounding_box", "")) or None,
                        model_version=str(det.get("model_version", "v1"))[:32],
                    )
                    session.add(ext_rec)
                    ai_records.append(ext_rec)
            session.flush()

            if match["segment_id"]:
                seg_stmt = (
                    select(RoadSegment)
                    .options(*road_segment_load_options(session))
                    .where(RoadSegment.segment_id == match["segment_id"])
                )
                if dialect_name == "mysql":
                    seg_stmt = seg_stmt.with_for_update()
                seg = session.execute(seg_stmt).scalar_one_or_none()
                if seg is not None:
                    recalculate_segment_assessment(session, seg)
                    invalidate_mvt_tile_cache()
                    invalidate_activation_cache()
                    invalidate_search_cache()

            result = {
                "report_id": report.report_id,
                "segment_id": report.segment_id,
                "matching_status": report.matching_status,
                "processing_status": report.processing_status,
                "match_distance_m": report.match_distance_m,
                "duplicate_group_id": report.duplicate_group_id,
                "duplicate_of_report_id": report.duplicate_of_report_id,
                "issue_type": issue_type or None,
                "privacy_status": report.privacy_status,
                "faces_detected": int(priv_rec.faces_detected or 0),
                "plates_detected": int(priv_rec.plates_detected or 0),
                "processed_image_storage_key": (
                    report.processed_image_storage_key if report.privacy_status == "redacted" else None
                ),
                "ai_status": ai_status,
                "ai_backend": ai_backend,
                "ai_model_version": ai_model_version,
                "ai_inference_ms": ai_inference_ms,
                "image_count": len(uploaded_images),
                "per_image_results": per_image_results,
                "ai_detections": [_serialize_ai_detection(rec) for rec in ai_records],
            }

    return _ok(result, status=201)


@bp.post("/ai/detect-damage")
def run_standalone_damage_detection():
    """Authorized staff endpoint to run standalone YOLOv8n road damage detection on one or more road photos."""
    try:
        _require_staff_principal(("administration", "civil_engineer"))
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    cfg = current_app.extensions["srams"]["config"]
    file_objs = (
        request.files.getlist("images")
        or request.files.getlist("photographs")
        or request.files.getlist("image")
    )
    if not file_objs:
        return _err(400, "IMAGE_REQUIRED", "Multipart image file field 'image' or 'images' is required.")

    per_image: List[Dict[str, object]] = []
    first_out = None
    for idx, file_obj in enumerate(file_objs):
        image_bytes = file_obj.read()
        if not image_bytes:
            return _err(400, "EMPTY_IMAGE", "Uploaded image is empty.")
        if len(image_bytes) > cfg.max_image_upload_bytes:
            return _err(413, "IMAGE_TOO_LARGE", "Uploaded photograph exceeds maximum allowed size.")

        ai_out = detect_road_damage(
            image_bytes,
            model_path=cfg.ai_damage_model_path,
            enabled=cfg.ai_damage_enabled,
            conf_threshold=cfg.ai_damage_confidence_threshold,
            iou_threshold=cfg.ai_damage_iou_threshold,
            class_thresholds=getattr(cfg, "ai_damage_class_thresholds", None),
        )
        if ai_out.status == "invalid_image":
            return _err(400, "INVALID_IMAGE", "Uploaded file is not a valid image.")
        if first_out is None:
            first_out = ai_out
        item = ai_out.to_api_dict()
        item["image_index"] = idx
        item["filename"] = getattr(file_obj, "filename", None) or f"image_{idx + 1}.jpg"
        per_image.append(item)

    payload = first_out.to_api_dict() if first_out is not None else {}
    payload["image_count"] = len(per_image)
    payload["images"] = per_image
    return _ok(payload)


@bp.get("/reports/<report_id>")
def get_citizen_report(report_id: str):
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    with db.session() as session:
        rep = session.get(CitizenReport, report_id)
        if rep is None:
            return _err(404, "REPORT_NOT_FOUND", "Citizen report not found.")
        priv = session.execute(
            select(ImagePrivacyRecord).where(ImagePrivacyRecord.report_id == report_id)
        ).scalar_one_or_none()
        all_dets = (
            session.execute(
                select(AiDetectionResult)
                .where(AiDetectionResult.report_id == report_id)
                .order_by(AiDetectionResult.confidence.desc())
            )
            .scalars()
            .all()
        )
        issue_det = next((d for d in all_dets if d.model_version == "citizen_issue_tag"), None)
        ai_dets = [_serialize_ai_detection(d) for d in all_dets if d.model_version != "citizen_issue_tag"]
        return _ok(
            {
                "report_id": rep.report_id,
                "segment_id": rep.segment_id,
                "latitude": rep.latitude,
                "longitude": rep.longitude,
                "location_accuracy_m": rep.location_accuracy_m,
                "camera_bearing_deg": rep.camera_bearing_deg,
                "matching_status": rep.matching_status,
                "processing_status": rep.processing_status,
                "match_distance_m": rep.match_distance_m,
                "duplicate_group_id": rep.duplicate_group_id,
                "duplicate_of_report_id": rep.duplicate_of_report_id,
                "issue_type": issue_det.damage_type if issue_det else None,
                "ai_detections": ai_dets,
                "description": rep.description,
                "privacy_status": rep.privacy_status,
                "faces_detected": int(priv.faces_detected) if priv else 0,
                "plates_detected": int(priv.plates_detected) if priv else 0,
                "processed_image_storage_key": (
                    rep.processed_image_storage_key if rep.privacy_status == "redacted" else None
                ),
                "submitted_at": rep.submitted_at.isoformat(),
                "captured_at": rep.captured_at.isoformat() if rep.captured_at else None,
            }
        )


@bp.get("/reports/<report_id>/preview")
def get_citizen_report_preview(report_id: str):
    """Serve ONLY EXIF-stripped redacted preview JPEG when privacy processing succeeded; never serves originals."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    cfg = current_app.extensions["srams"]["config"]
    with db.session() as session:
        rep = session.get(CitizenReport, report_id)
        if rep is None or rep.privacy_status != "redacted" or not rep.processed_image_storage_key:
            return _err(404, "PREVIEW_UNAVAILABLE", "Sanitized report image preview is not available.")
        rel_key = str(rep.processed_image_storage_key).replace("\\", "/").lstrip("/")

    redacted_root = os.path.realpath(os.path.join(cfg.gis_privacy_storage_dir, "redacted_previews"))
    candidate = os.path.realpath(os.path.join(cfg.gis_privacy_storage_dir, rel_key))
    if not candidate.startswith(redacted_root + os.sep) or not os.path.isfile(candidate):
        return _err(404, "PREVIEW_UNAVAILABLE", "Sanitized report image preview file not found.")

    resp = send_file(candidate, mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "public, max-age=300"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


def _resolve_cookie_staff_principal(
    required_roles: Optional[Tuple[str, ...]] = None,
    *,
    enforce_csrf: bool = True,
) -> Optional[Dict[str, object]]:
    srams = current_app.extensions["srams"]
    config = srams["config"]
    db = srams["database"]

    def _build_scope_payload(department_id: str) -> Dict[str, object]:
        with db.session() as session:
            dept = session.execute(
                select(Department).where(Department.department_id == department_id)
            ).scalar_one_or_none()
            if dept is None:
                return {
                    "governing_body_id": "",
                    "governing_body_name": "",
                    "jurisdiction_scope": None,
                    "authorized_region_ids": [],
                    "state_region_id": None,
                }
            scope = resolve_department_gis_scope(session, dept)
            return {
                "governing_body_id": dept.governing_body_id,
                "governing_body_name": dept.governing_body_name,
                "jurisdiction_scope": scope.get("jurisdiction_scope"),
                "authorized_region_ids": list(scope.get("authorized_region_ids") or []),
                "state_region_id": scope.get("state_region_id"),
            }

    if required_roles is None or "administration" in required_roles:
        admin_cookie = read_browser_session_token()
        if admin_cookie:
            from ..services.authentication_service import AuthError as SessionAuthError

            try:
                auth_ctx = srams["authentication"].verify_session(admin_cookie)
            except SessionAuthError:
                auth_ctx = None
            except Exception:
                auth_ctx = None
            if auth_ctx is not None:
                if enforce_csrf and request.method in MUTATING_METHODS:
                    if not is_valid_csrf_request(auth_ctx["csrf_token"], config.allowed_origins):
                        raise AuthError(
                            403,
                            "CSRF_INVALID",
                            "Invalid or missing security token. Please refresh and try again.",
                        )
                user = auth_ctx["user"]
                scope_payload = _build_scope_payload(str(user["department_id"]))
                return {
                    "role_type": "administration",
                    "auth_transport": "cookie_session",
                    "department_id": user["department_id"],
                    "department_name": user["department_name"],
                    "administration_id": user["administration_id"],
                    "role": user["role"],
                    "admin_number": user["admin_number"],
                    **scope_payload,
                }

    if required_roles is None or "civil_engineer" in required_roles:
        eng_cookie = read_engineer_session_token()
        if eng_cookie:
            from ..services.engineer_auth_service import EngineerAuthError

            try:
                eng_ctx = srams["engineer_auth"].verify_session(eng_cookie)
            except EngineerAuthError:
                eng_ctx = None
            except Exception:
                eng_ctx = None
            if eng_ctx is not None:
                if enforce_csrf and request.method in MUTATING_METHODS:
                    if not is_valid_csrf_request(eng_ctx["csrf_token"], config.allowed_origins):
                        raise AuthError(
                            403,
                            "CSRF_INVALID",
                            "Invalid or missing security token. Please refresh and try again.",
                        )
                eng = eng_ctx["engineer"]
                scope_payload = _build_scope_payload(str(eng["department_id"]))
                return {
                    "role_type": "civil_engineer",
                    "auth_transport": "cookie_session",
                    "department_id": eng["department_id"],
                    "department_name": eng["department_name"],
                    "engineer_code": eng.get("engineer_code") or eng["engineer_id"],
                    "engineer_id": eng["engineer_id"],
                    "full_name": eng["full_name"],
                    **scope_payload,
                }

    return None


def _resolve_staff_principal_from_request(
    required_roles: Optional[Tuple[str, ...]] = None,
    *,
    optional: bool = False,
) -> Optional[Dict[str, object]]:
    auth_header = request.headers.get("Authorization")
    token = extract_bearer_token(auth_header)
    if token == "__malformed__":
        raise AuthError(401, "INVALID_TOKEN", "Malformed Authorization Bearer header.")
    if token is not None:
        srams_ext = current_app.extensions["srams"]
        auth_service = srams_ext.get("auth") or srams_ext["auth_service"]
        return auth_service.verify_request_token(token, required_role_types=required_roles)

    cookie_principal = _resolve_cookie_staff_principal(required_roles)
    if cookie_principal is not None:
        return cookie_principal

    if optional:
        return None
    raise AuthError(401, "MISSING_TOKEN", "Authorization Bearer token or authenticated session required.")


def _require_staff_principal(required_roles: Tuple[str, ...]):
    principal = _resolve_staff_principal_from_request(required_roles, optional=False)
    return principal


def _resolve_department_gis_context(session, principal: Dict[str, object]) -> Dict[str, object]:
    """Resolve authoritative department viewport and region metadata from persisted AdminRegion rows."""
    gis_scope = principal.get("gis_scope") or principal
    authorized_ids = [str(r) for r in (gis_scope.get("authorized_region_ids") or []) if r]
    scope_level = str(gis_scope.get("scope_level") or ("municipality" if authorized_ids else "unmapped"))
    if not authorized_ids:
        return {
            "gis_configured": False,
            "scope_level": "unmapped",
            "authorized_region_ids": [],
            "authorized_regions": [],
            "initial_viewport": None,
        }

    regions = (
        session.execute(
            select(AdminRegion).where(AdminRegion.region_id.in_(authorized_ids))
        )
        .scalars()
        .all()
    )
    if not regions:
        return {
            "gis_configured": False,
            "scope_level": "unmapped",
            "authorized_region_ids": [],
            "authorized_regions": [],
            "initial_viewport": None,
        }

    primary = regions[0]
    center_lat = round((float(primary.min_lat) + float(primary.max_lat)) / 2.0, 5)
    center_lon = round((float(primary.min_lon) + float(primary.max_lon)) / 2.0, 5)
    zoom = 12 if primary.region_type == "municipality" else 10
    viewport = {
        "lat": center_lat,
        "lon": center_lon,
        "zoom": zoom,
        "label": primary.name,
        "bbox": [primary.min_lon, primary.min_lat, primary.max_lon, primary.max_lat],
    }

    return {
        "gis_configured": True,
        "scope_level": scope_level,
        "authorized_region_ids": authorized_ids,
        "authorized_regions": [
            {
                "region_id": str(r.region_id),
                "name": r.name,
                "region_type": r.region_type,
                "bbox": [r.min_lon, r.min_lat, r.max_lon, r.max_lat],
            }
            for r in regions
        ],
        "initial_viewport": viewport,
    }


@bp.get("/gis/principal")
def get_gis_staff_principal():
    """Resolve authenticated staff principal and authoritative jurisdiction from Bearer token or cookie session."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")
    try:
        principal = _resolve_staff_principal_from_request(optional=False)
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)
    with db.session() as session:
        gis_context = _resolve_department_gis_context(session, principal)
    resp = _ok({"authenticated": True, "principal": principal, "gis_context": gis_context})
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _segment_in_authorized_regions(seg: RoadSegment, allowed_region_ids: List[str]) -> bool:
    if not allowed_region_ids:
        return False
    allowed = set(allowed_region_ids)
    return any(
        rid in allowed
        for rid in (
            seg.country_region_id,
            seg.state_region_id,
            seg.district_region_id,
            seg.subdistrict_region_id,
            seg.municipality_region_id,
        )
        if rid
    )


@bp.get("/gis/reports")
def list_jurisdiction_reports():
    """Authenticated Administrator / Civil Engineer endpoint for reviewing citizen reports in their jurisdiction."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    try:
        principal = _require_staff_principal(("administration", "civil_engineer"))
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    allowed = principal.get("authorized_region_ids") or []
    if not allowed:
        return _ok({"items": [], "authorized_jurisdiction": principal.get("governing_body_name")})

    try:
        limit = min(max(int(request.args.get("limit", "25")), 1), 100)
        offset = max(int(request.args.get("offset", "0")), 0)
    except ValueError:
        return _err(400, "INVALID_PAGINATION", "Invalid limit or offset.")

    with db.session() as session:
        rows = (
            session.execute(
                select(CitizenReport, RoadSegment.road_name, RoadSegment.condition, RoadSegment.maintenance_priority)
                .join(RoadSegment, CitizenReport.segment_id == RoadSegment.segment_id)
                .where(
                    or_(
                        RoadSegment.country_region_id.in_(allowed),
                        RoadSegment.state_region_id.in_(allowed),
                        RoadSegment.district_region_id.in_(allowed),
                        RoadSegment.subdistrict_region_id.in_(allowed),
                        RoadSegment.municipality_region_id.in_(allowed),
                    )
                )
                .order_by(CitizenReport.submitted_at.desc())
                .limit(limit)
                .offset(offset)
            )
            .all()
        )
        items = [
            {
                "report_id": rep.report_id,
                "segment_id": rep.segment_id,
                "road_name": road_name,
                "segment_condition": seg_cond,
                "maintenance_priority": seg_prio,
                "latitude": rep.latitude,
                "longitude": rep.longitude,
                "matching_status": rep.matching_status,
                "privacy_status": rep.privacy_status,
                "processed_image_storage_key": (
                    rep.processed_image_storage_key if rep.privacy_status == "redacted" else None
                ),
                "description": rep.description,
                "submitted_at": rep.submitted_at.isoformat(),
            }
            for rep, road_name, seg_cond, seg_prio in rows
        ]
    return _ok({"items": items, "limit": limit, "offset": offset, "authorized_jurisdiction": principal.get("governing_body_name")})


def _parse_scheduled_date(raw_date: Optional[str]) -> Optional[str]:
    clean = str(raw_date or "").strip()
    if not clean:
        return None
    try:
        parsed = datetime.strptime(clean, "%Y-%m-%d")
        return parsed.strftime("%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("scheduled_date must use YYYY-MM-DD format.") from exc


@bp.post("/road-segments/<segment_id>/inspections")
def submit_road_inspection(segment_id: str):
    """Field condition verification, optional sanitized evidence photo & inspection logging for Civil Engineers."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    try:
        principal = _require_staff_principal(("civil_engineer",))
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    cfg = current_app.extensions["srams"]["config"]
    image_bytes: Optional[bytes] = None
    if request.content_type and "multipart/form-data" in request.content_type:
        payload = request.form.to_dict()
        file_obj = request.files.get("image")
        if file_obj is not None:
            image_bytes = file_obj.read()
    else:
        payload = request.get_json(silent=True) or {}

    if image_bytes is not None and len(image_bytes) > cfg.max_image_upload_bytes:
        return _err(413, "IMAGE_TOO_LARGE", "Uploaded inspection photograph exceeds 10 MB limit.")

    condition = str(payload.get("condition", "")).strip().lower()
    if condition not in {"green", "yellow", "red"}:
        return _err(400, "INVALID_CONDITION", "Verified engineering inspection requires condition: green, yellow, or red.")

    priority = str(payload.get("maintenance_priority", "")).strip().lower()
    work_status = str(payload.get("work_status", "scheduled")).strip().lower()
    notes = str(payload.get("inspection_notes", "")).strip()[:2000] or None
    if work_status not in VALID_WORK_STATUSES:
        return _err(400, "INVALID_WORK_STATUS", "Invalid maintenance work_status.")

    try:
        scheduled_date = _parse_scheduled_date(payload.get("scheduled_date"))
    except ValueError as exc:
        return _err(400, "INVALID_SCHEDULED_DATE", str(exc))

    with db.session() as session:
        with session.begin():
            dialect_name = session.get_bind().dialect.name
            stmt = (
                select(RoadSegment)
                .options(*road_segment_load_options(session))
                .where(RoadSegment.segment_id == segment_id)
            )
            if dialect_name == "mysql":
                stmt = stmt.with_for_update()
            seg = session.execute(stmt).scalar_one_or_none()
            if seg is None:
                return _err(404, "SEGMENT_NOT_FOUND", "Road segment not found.")
            if not _segment_in_authorized_regions(seg, principal.get("authorized_region_ids") or []):
                return _err(
                    403,
                    "JURISDICTION_FORBIDDEN",
                    "This road segment lies outside your assigned Civil Engineer jurisdiction.",
                )

            if not priority or priority not in VALID_PRIORITIES:
                priority = {"red": "high", "yellow": "medium", "green": "low"}[condition]

            importance = ROAD_IMPORTANCE_WEIGHTS.get(seg.highway, 0.35)
            cond_weight = {"red": 1.0, "yellow": 0.6, "green": 0.15}[condition]
            prio_score = round((cond_weight * 60.0) + (importance * 25.0) + min(seg.report_count * 2.0, 15.0), 2)

            prev_cond = seg.condition
            prev_prio = seg.maintenance_priority
            now = datetime.now(timezone.utc).replace(tzinfo=None)

            seg.condition = condition
            seg.assessment_status = ASSESSMENT_VERIFIED
            seg.maintenance_priority = priority
            seg.maintenance_priority_score = prio_score
            seg.last_assessed_at = now

            action = RoadMaintenanceAction(
                segment_id=seg.segment_id,
                actor_role="civil_engineer",
                actor_id=str(principal["engineer_code"]),
                department_id=str(principal["department_id"]),
                assigned_engineer_code=str(principal["engineer_code"]),
                scheduled_date=scheduled_date,
                previous_condition=prev_cond,
                new_condition=condition,
                previous_priority=prev_prio,
                new_priority=priority,
                work_status=work_status,
                inspection_notes=notes,
                evidence_privacy_status="no_image" if not image_bytes else "pending",
                created_at=now,
            )
            session.add(action)
            session.flush()

            if image_bytes:
                storage_root = cfg.gis_privacy_storage_dir
                os.makedirs(os.path.join(storage_root, "private_originals"), exist_ok=True)
                os.makedirs(os.path.join(storage_root, "redacted_previews"), exist_ok=True)
                orig_key = f"private_originals/insp_{action.action_id}.bin"
                with open(os.path.join(storage_root, orig_key), "wb") as fh:
                    fh.write(image_bytes)
                action.evidence_original_key = orig_key
                red_out = sanitize_and_redact_image(image_bytes)
                action.evidence_privacy_status = red_out.status
                if red_out.status == "redacted" and red_out.redacted_jpeg_bytes:
                    red_key = f"redacted_previews/insp_{action.action_id}.jpg"
                    with open(os.path.join(storage_root, red_key), "wb") as rfh:
                        rfh.write(red_out.redacted_jpeg_bytes)
                    action.evidence_redacted_key = red_key

            assessment = RoadAssessment(
                segment_id=seg.segment_id,
                condition=condition,
                assessment_status=ASSESSMENT_VERIFIED,
                evidence_count=max(1, int(seg.report_count)),
                unique_damage_count=1 if condition in {"yellow", "red"} else 0,
                priority_score=prio_score,
                maintenance_priority=priority,
                algorithm_version="engineer_inspection_v1",
                assessed_at=now,
            )
            session.add(assessment)
            session.flush()
            invalidate_mvt_tile_cache()
            invalidate_activation_cache()
            invalidate_search_cache()

            return _ok(
                {
                    "segment_id": seg.segment_id,
                    "condition": seg.condition,
                    "assessment_status": seg.assessment_status,
                    "maintenance_priority": seg.maintenance_priority,
                    "maintenance_priority_score": seg.maintenance_priority_score,
                    "action": {
                        "action_id": action.action_id,
                        "actor_role": action.actor_role,
                        "actor_id": action.actor_id,
                        "assigned_engineer_code": action.assigned_engineer_code,
                        "scheduled_date": action.scheduled_date,
                        "work_status": action.work_status,
                        "inspection_notes": action.inspection_notes,
                        "evidence_privacy_status": action.evidence_privacy_status,
                        "evidence_redacted_key": action.evidence_redacted_key,
                        "created_at": action.created_at.isoformat(),
                    },
                },
                status=201,
            )


@bp.patch("/road-segments/<segment_id>/maintenance")
def update_road_maintenance(segment_id: str):
    """Maintenance priority / engineer assignment / work-order scheduling reserved for verified staff."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    try:
        principal = _require_staff_principal(("administration", "civil_engineer"))
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    payload = request.get_json(silent=True) or {}
    work_status = str(payload.get("work_status", "")).strip().lower()
    if work_status not in VALID_WORK_STATUSES:
        return _err(400, "INVALID_WORK_STATUS", "work_status must be reported, scheduled, in_progress, or completed.")

    priority = str(payload.get("maintenance_priority", "")).strip().lower()
    if priority and priority not in VALID_PRIORITIES:
        return _err(400, "INVALID_PRIORITY", "Invalid maintenance_priority value.")
    notes = str(payload.get("inspection_notes", "")).strip()[:2000] or None
    assigned_eng_code = str(payload.get("assigned_engineer_code", "")).strip() or None
    try:
        scheduled_date = _parse_scheduled_date(payload.get("scheduled_date"))
    except ValueError as exc:
        return _err(400, "INVALID_SCHEDULED_DATE", str(exc))

    with db.session() as session:
        with session.begin():
            dialect_name = session.get_bind().dialect.name
            stmt = (
                select(RoadSegment)
                .options(*road_segment_load_options(session))
                .where(RoadSegment.segment_id == segment_id)
            )
            if dialect_name == "mysql":
                stmt = stmt.with_for_update()
            seg = session.execute(stmt).scalar_one_or_none()
            if seg is None:
                return _err(404, "SEGMENT_NOT_FOUND", "Road segment not found.")
            if not _segment_in_authorized_regions(seg, principal.get("authorized_region_ids") or []):
                return _err(
                    403,
                    "JURISDICTION_FORBIDDEN",
                    "This road segment lies outside your authorized municipal jurisdiction.",
                )

            if assigned_eng_code:
                target_dept_id = None
                target_status = None
                target_eng = session.execute(
                    select(CivilEngineer).where(CivilEngineer.engineer_code == assigned_eng_code)
                ).scalar_one_or_none()
                if target_eng is not None:
                    target_dept_id = target_eng.department_id
                    target_status = target_eng.status
                elif sa_inspect(session.get_bind()).has_table("engineers"):
                    portal_eng = session.execute(
                        select(Engineer).where(Engineer.engineer_id == assigned_eng_code)
                    ).scalar_one_or_none()
                    if portal_eng is not None:
                        target_dept_id = portal_eng.department_id
                        target_status = portal_eng.status

                if target_dept_id is None or target_dept_id != principal["department_id"]:
                    return _err(
                        403,
                        "INVALID_ENGINEER_ASSIGNMENT",
                        "Assigned Civil Engineer must belong to your registered department.",
                    )
                if target_status != "ACTIVE":
                    return _err(
                        400,
                        "INACTIVE_ENGINEER",
                        "Cannot assign maintenance work to a disabled Civil Engineer.",
                    )

            prev_prio = seg.maintenance_priority
            next_prio = priority or prev_prio
            seg.maintenance_priority = next_prio

            actor_id = (
                str(principal["engineer_code"])
                if principal.get("role_type") == "civil_engineer"
                else str(principal["administration_id"])
            )
            action = RoadMaintenanceAction(
                segment_id=seg.segment_id,
                actor_role=str(principal["role_type"]),
                actor_id=actor_id,
                department_id=str(principal["department_id"]),
                assigned_engineer_code=assigned_eng_code,
                scheduled_date=scheduled_date,
                previous_condition=seg.condition,
                new_condition=seg.condition,
                previous_priority=prev_prio,
                new_priority=next_prio,
                work_status=work_status,
                inspection_notes=notes,
            )
            session.add(action)
            session.flush()
            invalidate_mvt_tile_cache()
            invalidate_activation_cache()
            invalidate_search_cache()

            return _ok(
                {
                    "segment_id": seg.segment_id,
                    "condition": seg.condition,
                    "maintenance_priority": seg.maintenance_priority,
                    "action": {
                        "action_id": action.action_id,
                        "actor_role": action.actor_role,
                        "actor_id": action.actor_id,
                        "assigned_engineer_code": action.assigned_engineer_code,
                        "scheduled_date": action.scheduled_date,
                        "previous_priority": action.previous_priority,
                        "new_priority": action.new_priority,
                        "work_status": action.work_status,
                        "inspection_notes": action.inspection_notes,
                        "created_at": action.created_at.isoformat() if action.created_at else None,
                    },
                }
            )


@bp.get("/gis/maintenance")
def list_jurisdiction_maintenance():
    """Admin/Civil Engineer oversight queue of road inspections and maintenance work orders."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    try:
        principal = _require_staff_principal(("administration", "civil_engineer"))
    except AuthError as exc:
        return _err(exc.status, exc.code, exc.message)

    allowed = principal.get("authorized_region_ids") or []
    if not allowed:
        return _ok(
            {
                "items": [],
                "status_counts": {ws: 0 for ws in sorted(VALID_WORK_STATUSES)},
                "authorized_jurisdiction": principal.get("governing_body_name"),
            }
        )

    work_status = request.args.get("work_status", "").strip().lower()
    try:
        limit = min(max(int(request.args.get("limit", "25")), 1), 100)
        offset = max(int(request.args.get("offset", "0")), 0)
    except ValueError:
        return _err(400, "INVALID_PAGINATION", "Invalid limit or offset.")

    with db.session() as session:
        stmt = (
            select(
                RoadMaintenanceAction,
                RoadSegment.road_name,
                RoadSegment.road_ref,
                RoadSegment.condition,
                RoadSegment.maintenance_priority,
                RoadSegment.highway,
            )
            .join(RoadSegment, RoadMaintenanceAction.segment_id == RoadSegment.segment_id)
            .where(
                or_(
                    RoadSegment.country_region_id.in_(allowed),
                    RoadSegment.state_region_id.in_(allowed),
                    RoadSegment.district_region_id.in_(allowed),
                    RoadSegment.subdistrict_region_id.in_(allowed),
                    RoadSegment.municipality_region_id.in_(allowed),
                )
            )
        )
        if work_status and work_status in VALID_WORK_STATUSES:
            stmt = stmt.where(RoadMaintenanceAction.work_status == work_status)
        rows = (
            session.execute(
                stmt.order_by(RoadMaintenanceAction.created_at.desc()).limit(limit).offset(offset)
            )
            .all()
        )
        items = [
            {
                "action_id": act.action_id,
                "segment_id": act.segment_id,
                "road_name": rname,
                "road_ref": rref,
                "highway": highway,
                "segment_condition": seg_cond,
                "new_condition": act.new_condition,
                "previous_condition": act.previous_condition,
                "maintenance_priority": seg_prio,
                "new_priority": act.new_priority,
                "previous_priority": act.previous_priority,
                "actor_role": act.actor_role,
                "actor_id": act.actor_id,
                "assigned_engineer_code": act.assigned_engineer_code,
                "scheduled_date": act.scheduled_date,
                "work_status": act.work_status,
                "inspection_notes": act.inspection_notes,
                "evidence_privacy_status": act.evidence_privacy_status,
                "evidence_redacted_key": (
                    act.evidence_redacted_key if act.evidence_privacy_status == "redacted" else None
                ),
                "created_at": act.created_at.isoformat() if act.created_at else None,
            }
            for act, rname, rref, seg_cond, seg_prio, highway in rows
        ]
    return _ok(
        {
            "items": items,
            "total": len(items),
            "limit": limit,
            "offset": offset,
            "authorized_jurisdiction": principal.get("governing_body_name"),
        }
    )


@bp.get("/maintenance/<action_id>/evidence")
def get_maintenance_evidence_preview(action_id: str):
    """Serve ONLY EXIF-stripped, face/plate-redacted inspection evidence JPEG."""
    db = _db_session_or_error()
    if db is None:
        return _err(503, "SERVICE_UNAVAILABLE", "GIS database is not configured.")

    cfg = current_app.extensions["srams"]["config"]
    with db.session() as session:
        act = session.get(RoadMaintenanceAction, action_id)
        if (
            act is None
            or act.evidence_privacy_status != "redacted"
            or not act.evidence_redacted_key
        ):
            return _err(404, "EVIDENCE_UNAVAILABLE", "Sanitized inspection evidence photo is not available.")
        rel_key = str(act.evidence_redacted_key).replace("\\", "/").lstrip("/")

    redacted_root = os.path.realpath(os.path.join(cfg.gis_privacy_storage_dir, "redacted_previews"))
    candidate = os.path.realpath(os.path.join(cfg.gis_privacy_storage_dir, rel_key))
    if not candidate.startswith(redacted_root + os.sep) or not os.path.isfile(candidate):
        return _err(404, "EVIDENCE_UNAVAILABLE", "Sanitized inspection evidence file not found.")

    resp = send_file(candidate, mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "public, max-age=300"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp
