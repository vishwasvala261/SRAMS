"""
Road Management / GIS Lookup Adapter.

Queries internal SRAMS `road_segments` + `road_way_metadata` in MySQL when integrated,
or an explicitly configured external `ROAD_LOOKUP_API_URL` endpoint.
When neither is configured/populated or a road is not found inside authorized scope,
returns a clean manual fallback payload without fabricating road records.
"""

import json
import logging
import re
from typing import Dict, List, Optional
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError

from ..models import Department
from ..models.gis import AdminRegion, RoadSegment, RoadWayMetadata
from ..utils.validators import normalize_road_id
from .auth_service import resolve_department_gis_scope

logger = logging.getLogger("srams.road_lookup")

_OSM_PREFIX_RE = re.compile(r"^(?:OSM[-_:]?|WAY[-_:]?)?(\d{4,18})$", re.IGNORECASE)


def _norm_highway_ref(raw: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", raw.upper())


class RoadLookupService:
    def __init__(
        self,
        api_base_url: str = "",
        timeout_seconds: float = 3.0,
        database=None,
    ):
        self._api_base_url = (api_base_url or "").strip().rstrip("/")
        self._timeout = timeout_seconds
        self._database = database

    @property
    def is_configured(self) -> bool:
        return bool(self._api_base_url)

    def _lookup_internal_gis(
        self,
        raw_road_id: str,
        road_id: str,
        auth_user: Optional[Dict[str, object]] = None,
    ) -> Optional[Dict[str, object]]:
        if self._database is None or not self._database.is_configured:
            return None

        try:
            with self._database.session() as session:
                # Confirm GIS road data actually exists in DB; empty SQLite test DBs
                # fall back cleanly to manual mode unless road rows are seeded.
                has_any_segment = session.execute(
                    select(RoadSegment.segment_id).where(RoadSegment.active.is_(True)).limit(1)
                ).scalar_one_or_none()
                if has_any_segment is None:
                    return None

                allowed_region_ids: List[str] = []
                if auth_user and auth_user.get("department_id"):
                    dept = session.execute(
                        select(Department).where(
                            Department.department_id == str(auth_user["department_id"])
                        )
                    ).scalar_one_or_none()
                    if dept is not None:
                        scope = resolve_department_gis_scope(session, dept)
                        allowed_region_ids = list(scope.get("authorized_region_ids") or [])

                clean_raw = str(raw_road_id or "").strip()
                norm_ref = _norm_highway_ref(clean_raw)
                osm_match = _OSM_PREFIX_RE.match(clean_raw)
                osm_way_id = int(osm_match.group(1)) if osm_match else None

                match_clauses = [
                    RoadSegment.segment_id == clean_raw,
                    RoadSegment.segment_key == clean_raw.lower(),
                    RoadSegment.road_ref == clean_raw,
                    RoadSegment.road_name == clean_raw,
                    RoadWayMetadata.normalized_refs.like(f"%{norm_ref}%") if norm_ref else False,
                    RoadWayMetadata.raw_ref == clean_raw,
                    RoadWayMetadata.name == clean_raw,
                ]
                match_clauses = [c for c in match_clauses if c is not False]
                if osm_way_id is not None:
                    match_clauses.append(RoadSegment.primary_osm_way_id == osm_way_id)

                stmt = (
                    select(RoadSegment, RoadWayMetadata)
                    .outerjoin(
                        RoadWayMetadata,
                        RoadSegment.primary_osm_way_id == RoadWayMetadata.osm_way_id,
                    )
                    .where(RoadSegment.active.is_(True), or_(*match_clauses))
                )

                # Enforce server-side department jurisdiction scope when mapped in GIS.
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

                row = session.execute(stmt.limit(1)).first()
                if row is None:
                    return {
                        "available": True,
                        "found": False,
                        "road_id": road_id,
                        "location": "",
                        "source": "manual",
                        "message": "No matching active road record found in your GIS jurisdiction. Enter location manually if needed.",
                    }

                seg, meta = row
                region_ids = [
                    rid
                    for rid in (
                        seg.municipality_region_id,
                        seg.subdistrict_region_id,
                        seg.district_region_id,
                        seg.state_region_id,
                    )
                    if rid
                ]
                region_names: Dict[str, str] = {}
                if region_ids:
                    for reg in session.execute(
                        select(AdminRegion.region_id, AdminRegion.name).where(
                            AdminRegion.region_id.in_(region_ids)
                        )
                    ).all():
                        region_names[str(reg[0])] = str(reg[1])

                display_name = (
                    (meta.name if meta and meta.name else None)
                    or seg.road_name
                    or (meta.raw_ref if meta and meta.raw_ref else None)
                    or seg.road_ref
                    or f"OSM Way {seg.primary_osm_way_id}"
                )
                area_parts = [
                    region_names[rid]
                    for rid in region_ids
                    if rid in region_names and region_names[rid]
                ]
                loc_parts = [display_name] + area_parts
                location_str = ", ".join(dict.fromkeys(p for p in loc_parts if p))

                return {
                    "available": True,
                    "found": True,
                    "road_id": road_id,
                    "segment_id": seg.segment_id,
                    "primary_osm_way_id": seg.primary_osm_way_id,
                    "road_name": display_name,
                    "road_ref": seg.road_ref or (meta.raw_ref if meta else None),
                    "highway": seg.highway,
                    "condition": seg.condition,
                    "assessment_status": seg.assessment_status,
                    "location": location_str[:255],
                    "source": "gis",
                    "message": "Location retrieved from SRAMS GIS database. Review and adjust if needed.",
                }
        except SQLAlchemyError:
            logger.exception("Internal GIS road lookup failed for road_id=%s", road_id)
            return None

    def lookup_road(
        self,
        raw_road_id: str,
        auth_user: Optional[Dict[str, object]] = None,
    ) -> Dict[str, object]:
        road_id = normalize_road_id(raw_road_id)
        if not road_id:
            return {
                "available": self.is_configured or bool(
                    self._database is not None and self._database.is_configured
                ),
                "found": False,
                "road_id": "",
                "location": "",
                "source": "manual",
                "message": "Enter a Road ID to check location details.",
            }

        if self._api_base_url:
            target_url = f"{self._api_base_url}/{quote(road_id, safe='')}"
            try:
                req = Request(target_url, headers={"Accept": "application/json"}, method="GET")
                with urlopen(req, timeout=self._timeout) as resp:
                    if getattr(resp, "status", 200) != 200:
                        raise URLError(f"Unexpected status {getattr(resp, 'status', 0)}")
                    payload = json.loads(resp.read().decode("utf-8"))
            except Exception:
                logger.info(
                    "Road GIS lookup did not resolve for road_id=%s; using manual fallback", road_id
                )
                return {
                    "available": False,
                    "found": False,
                    "road_id": road_id,
                    "location": "",
                    "source": "manual",
                    "message": "Unable to retrieve road location automatically. Please enter the location manually.",
                }

            road_data = (
                payload.get("road")
                if isinstance(payload, dict) and isinstance(payload.get("road"), dict)
                else payload
            )
            location = ""
            if isinstance(road_data, dict):
                location = str(
                    road_data.get("location")
                    or road_data.get("road_location")
                    or road_data.get("address")
                    or ""
                ).strip()

            if not location:
                return {
                    "available": True,
                    "found": False,
                    "road_id": road_id,
                    "location": "",
                    "source": "manual",
                    "message": "Road location was not found for this Road ID. Please enter the location manually.",
                }

            return {
                "available": True,
                "found": True,
                "road_id": road_id,
                "location": location[:255],
                "source": "gis",
                "message": "Location retrieved. Review and adjust if needed.",
            }

        internal = self._lookup_internal_gis(raw_road_id, road_id, auth_user=auth_user)
        if internal is not None:
            return internal

        return {
            "available": False,
            "found": False,
            "road_id": road_id,
            "location": "",
            "source": "manual",
            "message": "Automatic location lookup is not connected. Please enter the location manually.",
        }
