"""Jurisdiction-scoped geographic search with SRAMS-first data and OSM Nominatim fallback.

The external provider is called only for explicit submitted searches, never autocomplete. The
provider URL remains configurable, its User-Agent identifies this app, and a contact can be added.
"""

from __future__ import annotations

import json
import math
import threading
import time
from collections import OrderedDict
from typing import Dict, List, Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from shapely import wkt
from shapely.geometry import Point, mapping, shape
from shapely.ops import unary_union
from sqlalchemy import or_, select

from ..models.gis import AdminRegion
from ..services.auth_service import resolve_department_gis_scope

_provider_lock = threading.Lock()
_provider_cache: "OrderedDict[tuple, tuple[float, list]]" = OrderedDict()
_provider_last_request_at = 0.0
_CACHE_TTL_SECONDS = 300
_CACHE_LIMIT = 128


class PlaceSearchError(ValueError):
    pass


def _scope_geometry(session, department):
    scope = resolve_department_gis_scope(session, department)
    allowed_ids = [str(value) for value in scope.get("authorized_region_ids", []) if value]
    if not allowed_ids:
        raise PlaceSearchError("Administrator GIS jurisdiction is not configured.")
    regions = session.execute(
        select(AdminRegion).where(
            AdminRegion.region_id.in_(allowed_ids),
            AdminRegion.activation_status == "active",
            AdminRegion.verification_status == "verified",
        )
    ).scalars().all()
    valid = []
    for region in regions:
        try:
            geometry = wkt.loads(region.geometry)
            if not geometry.is_empty and geometry.is_valid:
                valid.append((region, geometry))
        except Exception:
            continue
    if not valid:
        raise PlaceSearchError("No verified active jurisdiction boundary is available for this administrator.")
    return scope, valid, unary_union([geometry for _, geometry in valid])


def _region_result(region, geometry, parent_name=None):
    center = geometry.representative_point()
    verified_boundary = (
        region.verification_status == "verified"
        and geometry.geom_type in {"Polygon", "MultiPolygon"}
        and geometry.is_valid
    )
    return {
        "result_id": f"srams:{region.region_id}",
        "source": "srams_admin_regions",
        "region_id": region.region_id,
        "name": region.name,
        "place_type": region.region_type,
        "parent_region_id": region.parent_region_id,
        "parent_region_name": parent_name,
        "center": [float(center.y), float(center.x)],
        "bbox": [float(value) for value in geometry.bounds],
        "boundary_geometry": mapping(geometry) if verified_boundary else None,
        "boundary_status": "verified" if verified_boundary else "unavailable",
        "boundary_source": region.source if verified_boundary else None,
        "verification_status": region.verification_status,
    }


def _search_database_regions(session, query, allowed_geometry):
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = session.execute(
        select(AdminRegion)
        .where(AdminRegion.name.ilike(f"%{escaped}%", escape="\\"))
        .order_by(AdminRegion.name_key.asc(), AdminRegion.region_id.asc())
        .limit(100)
    ).scalars().all()
    filtered = []
    for region in rows:
        try:
            geometry = wkt.loads(region.geometry)
            if geometry.is_empty or not geometry.is_valid:
                continue
            # Candidate polygons must be wholly inside the authorized scope. For point or
            # other non-area geometry, require the actual geometry to be covered by scope.
            if not allowed_geometry.covers(geometry):
                continue
            filtered.append((region, geometry))
        except Exception:
            continue
    parent_ids = {str(row.parent_region_id) for row, _ in filtered if row.parent_region_id}
    parents = {}
    if parent_ids:
        parents = {
            row.region_id: row.name
            for row in session.execute(select(AdminRegion).where(AdminRegion.region_id.in_(parent_ids))).scalars()
        }
    return [_region_result(row, geom, parents.get(str(row.parent_region_id))) for row, geom in filtered[:20]]


def _fetch_nominatim(url: str, contact: str, query: str, scope_bounds, timeout: float):
    min_lon, min_lat, max_lon, max_lat = scope_bounds
    params = urlencode({
        "q": query,
        "format": "jsonv2",
        "addressdetails": 1,
        "polygon_geojson": 1,
        "limit": 8,
        "viewbox": f"{min_lon},{max_lat},{max_lon},{min_lat}",
        "bounded": 1,
    })
    request = Request(
        f"{url.rstrip('/')}?{params}",
        headers={
            "Accept": "application/json",
            "User-Agent": f"SRAMS-Inspection-Location-Picker/1.0{f' (mailto:{contact})' if contact else ''}",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _search_external(query, scope_geometry, provider_url, contact, timeout):
    global _provider_last_request_at
    bounds = tuple(float(value) for value in scope_geometry.bounds)
    cache_key = (provider_url, query.casefold(), bounds)
    now = time.monotonic()
    with _provider_lock:
        cached = _provider_cache.get(cache_key)
        if cached and now - cached[0] < _CACHE_TTL_SECONDS:
            _provider_cache.move_to_end(cache_key)
            return cached[1], "cache"
        wait_for = 1.0 - (now - _provider_last_request_at)
        if wait_for > 0:
            time.sleep(wait_for)
        raw_items = _fetch_nominatim(provider_url, contact, query, bounds, timeout)
        _provider_last_request_at = time.monotonic()
        if not isinstance(raw_items, list):
            raise PlaceSearchError("Geographic search provider returned an invalid response.")
        results = []
        for item in raw_items:
            try:
                lat = float(item["lat"])
                lon = float(item["lon"])
                if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
                    continue
                point = Point(lon, lat)
                if not scope_geometry.covers(point):
                    continue
                raw_geometry = item.get("geojson")
                provider_geometry = shape(raw_geometry) if isinstance(raw_geometry, dict) else None
                # An external outline is navigational context only. It is never used as
                # authoritative jurisdiction evidence. Omit it if it crosses the scope.
                outline = None
                boundary_status = "unavailable"
                if provider_geometry is not None and provider_geometry.is_valid and scope_geometry.covers(provider_geometry):
                    outline = mapping(provider_geometry)
                    boundary_status = "provider_unverified"
                bbox_values = item.get("boundingbox")
                bbox = None
                if isinstance(bbox_values, list) and len(bbox_values) == 4:
                    south, north, west, east = (float(value) for value in bbox_values)
                    if all(math.isfinite(value) for value in (south, north, west, east)):
                        bbox = [west, south, east, north]
                results.append({
                    "result_id": f"osm:{item.get('osm_type', '')}:{item.get('osm_id', '')}",
                    "source": "osm_nominatim",
                    "provider_place_id": str(item.get("place_id") or ""),
                    "name": str(item.get("name") or item.get("display_name") or "").strip(),
                    "display_name": str(item.get("display_name") or "").strip(),
                    "place_type": str(item.get("type") or item.get("class") or "place"),
                    "center": [lat, lon],
                    "bbox": bbox,
                    "boundary_geometry": outline,
                    "boundary_status": boundary_status,
                    "boundary_source": "OpenStreetMap/Nominatim" if outline else None,
                    "region_id": None,
                    "parent_region_id": None,
                    "parent_region_name": None,
                })
            except (KeyError, TypeError, ValueError):
                continue
        _provider_cache[cache_key] = (time.monotonic(), results)
        _provider_cache.move_to_end(cache_key)
        while len(_provider_cache) > _CACHE_LIMIT:
            _provider_cache.popitem(last=False)
        return results, "nominatim"


def search_authorized_places(
    session,
    department,
    query: str,
    *,
    provider_url: str = "",
    provider_contact: str = "",
    provider_timeout: float = 5.0,
) -> Dict[str, object]:
    query = str(query or "").strip()
    if len(query) < 2 or len(query) > 120:
        raise PlaceSearchError("Enter a search term between 2 and 120 characters.")
    scope, authorized_regions, scope_geometry = _scope_geometry(session, department)
    results = _search_database_regions(session, query, scope_geometry)
    provider_status = "database_only"
    if not results and provider_url:
        try:
            results, provider_status = _search_external(
                query, scope_geometry, provider_url, provider_contact, provider_timeout
            )
        except Exception:
            provider_status = "unavailable"
            results = []
    elif not results:
        provider_status = "not_configured"
    return {
        "items": results,
        "query": query,
        "scope_level": scope.get("scope_level"),
        "search_source": "srams_admin_regions" if results and results[0].get("source") == "srams_admin_regions" else (
            "osm_nominatim" if results else None
        ),
        "fallback_status": provider_status,
        "boundary_notice": "Only verified SRAMS polygons are authoritative. External provider outlines, if returned, are unverified search context.",
        "jurisdiction_geometry_available": bool(authorized_regions),
    }
