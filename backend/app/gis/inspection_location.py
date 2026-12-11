"""Validate map-selected inspection locations against authorized SRAMS road data."""

import math
from typing import Dict

from sqlalchemy import inspect as sa_inspect, select
from shapely import wkt
from shapely.geometry import Point

from ..models.gis import AdminRegion, RoadSegment, road_segment_load_options, safe_segment_road_id
from ..services.auth_service import resolve_department_gis_scope
from .geometry_utils import point_to_line_distance_m


def validate_inspection_location(session, department, payload: dict, *, max_distance_m: float = 35.0) -> Dict[str, object]:
    segment_id = str(payload.get("road_segment_id") or "").strip()
    lat, lon = payload.get("latitude"), payload.get("longitude")
    if not segment_id and lat is None and lon is None:
        return {}
    try:
        lat, lon = float(lat), float(lon)
        if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("Provide valid WGS84 coordinates.")
    scope = resolve_department_gis_scope(session, department)
    allowed = [str(value) for value in (scope.get("authorized_region_ids") or []) if value]
    if not allowed:
        raise ValueError("No active SRAMS road jurisdiction is configured for this department.")

    if not segment_id:
        if str(payload.get("location_match_status") or "").lower() != "unmatched":
            raise ValueError("A location without a verified road segment must be explicitly marked unmatched.")
        if str(payload.get("location_source") or "").lower() != "manual_pin":
            raise ValueError("An unmatched location must use the manual-pin source.")
        if payload.get("manual_pin_confirmed") is not True:
            raise ValueError("Confirm that no verified road match is available before saving this pin.")
        candidates = session.execute(
            select(AdminRegion).where(
                AdminRegion.region_id.in_(allowed),
                AdminRegion.activation_status == "active",
                AdminRegion.verification_status == "verified",
            )
        ).scalars().all()
        point = Point(lon, lat)
        region = next((row for row in candidates if wkt.loads(row.geometry).covers(point)), None)
        if region is None:
            raise ValueError("Manual pin is outside the department's authorized, verified jurisdiction.")
        selected_region_id = str(payload.get("admin_region_id") or "").strip()
        if selected_region_id:
            selected_region = session.get(AdminRegion, selected_region_id)
            if selected_region is None or selected_region.verification_status != "verified":
                raise ValueError("Selected locality boundary is not a verified SRAMS region.")
            try:
                selected_geometry = wkt.loads(selected_region.geometry)
            except Exception as exc:
                raise ValueError("Selected locality boundary could not be verified.") from exc
            if not selected_geometry.is_valid or not selected_geometry.covers(point):
                raise ValueError("Selected point is outside the selected verified locality boundary.")
            if not any(wkt.loads(row.geometry).covers(selected_geometry) for row in candidates):
                raise ValueError("Selected locality is outside the department's authorized jurisdiction.")
            region = selected_region
        return {
            "road_segment_id": None,
            "road_id": None,
            "latitude": lat,
            "longitude": lon,
            "location_match_status": "unmatched",
            "location_source": "manual_pin",
            "admin_region_id": region.region_id,
            "admin_region_name": region.name,
            "match_distance_m": None,
        }

    if not sa_inspect(session.get_bind()).has_table("road_segments"):
        raise ValueError("SRAMS road data is unavailable for road-match verification.")

    seg = session.execute(
        select(RoadSegment)
        .options(*road_segment_load_options(session))
        .where(RoadSegment.segment_id == segment_id, RoadSegment.active.is_(True))
    ).scalar_one_or_none()
    if seg is None:
        raise ValueError("Selected road segment is not an active SRAMS road.")
    if not any(value in allowed for value in (
        seg.country_region_id, seg.state_region_id, seg.district_region_id,
        seg.subdistrict_region_id, seg.municipality_region_id,
    )):
        raise ValueError("Selected road segment is outside the department's authorized GIS jurisdiction.")
    canonical_road_ids = {
        str(value) for value in (safe_segment_road_id(seg), seg.road_ref) if value
    }
    requested_road_id = str(payload.get("road_id") or "").strip()
    if not canonical_road_ids or not requested_road_id or requested_road_id not in canonical_road_ids:
        raise ValueError("Road ID does not match the selected SRAMS road segment.")

    try:
        distance = point_to_line_distance_m(float(lon), float(lat), wkt.loads(seg.geometry))
    except Exception as exc:
        raise ValueError("Selected road geometry could not be verified.") from exc
    if distance > max_distance_m:
        raise ValueError(f"Selected pin is {distance:.1f} m from the road; choose a point within {max_distance_m:.0f} m.")

    region_id = seg.municipality_region_id or seg.subdistrict_region_id or seg.district_region_id or seg.state_region_id
    region = session.get(AdminRegion, region_id) if region_id else None
    return {
        "road_segment_id": seg.segment_id,
        "latitude": lat,
        "longitude": lon,
        "location_match_status": "matched",
        "admin_region_id": region_id,
        "admin_region_name": region.name if region else None,
        "match_distance_m": round(float(distance), 2),
    }
