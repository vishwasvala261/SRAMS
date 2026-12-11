"""Bounded, non-persistent OSM place and road-feature discovery for map previews.

Public OSM endpoints are development providers only. Production deployments should configure
an appropriately supported hosted provider with capacity and service terms for the application.
"""

from __future__ import annotations

import json
import math
import re
import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen


class OSMDiscoveryError(RuntimeError):
    """A bounded OSM discovery request failed or returned invalid data."""


_lock = threading.Lock()
_cache: OrderedDict[tuple, tuple[float, dict]] = OrderedDict()
_last_request = 0.0
_CACHE_TTL = 180
_CACHE_LIMIT = 64
_MAX_RESPONSE_BYTES = 2_000_000
_MAX_FEATURES = 100
_INDIA_BOUNDS = (68.0, 6.0, 98.0, 36.0)


def _bounded_bbox(raw, max_area: float = 0.04) -> tuple[float, float, float, float]:
    try:
        west, south, east, north = (float(value) for value in raw)
    except (TypeError, ValueError):
        raise OSMDiscoveryError("bbox must contain four numeric coordinates.")
    values = (west, south, east, north)
    if not all(math.isfinite(value) for value in values):
        raise OSMDiscoveryError("bbox coordinates must be finite.")
    if west >= east or south >= north or west < 68 or east > 98 or south < 6 or north > 36:
        raise OSMDiscoveryError("bbox must be ordered and inside India.")
    if (east - west) * (north - south) > max_area:
        raise OSMDiscoveryError("Viewport is too large; zoom in to discover road features.")
    return west, south, east, north


def _fetch_json(url: str, params: dict, *, timeout: float, user_agent: str, post_body=None) -> dict | list:
    if post_body is None:
        data = urlencode(params).encode("utf-8")
        request_url = f"{url}?{data.decode('utf-8')}"
        headers = {"Accept": "application/json", "User-Agent": user_agent}
        method = "GET"
    else:
        # The hosted Overpass API expects its query in the form field named `data`.
        # Posting the raw QL string is not the documented request contract.
        data = urlencode({"data": post_body}).encode("utf-8")
        request_url = url
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
            "User-Agent": user_agent,
        }
        method = "POST"
    request = Request(
        request_url,
        data=data if method == "POST" else None,
        headers=headers,
        method=method,
    )
    payload = None
    for attempt in range(2):
        try:
            with urlopen(request, timeout=timeout) as response:
                payload = response.read(_MAX_RESPONSE_BYTES + 1)
            break
        except HTTPError as exc:
            if attempt == 0 and (exc.code == 429 or 500 <= exc.code < 600):
                time.sleep(1.1)
                continue
            raise
    if len(payload) > _MAX_RESPONSE_BYTES:
        raise OSMDiscoveryError("OSM provider response exceeded the size limit.")
    try:
        return json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OSMDiscoveryError("OSM provider returned malformed JSON.") from exc


def _geocode(query: str, *, geocoder_url: str, user_agent: str, timeout: float) -> list:
    response = _fetch_json(
        geocoder_url,
        {"q": f"{query}, India", "format": "jsonv2", "limit": 3, "countrycodes": "in", "addressdetails": 1},
        timeout=timeout,
        user_agent=user_agent,
    )
    if not isinstance(response, list):
        raise OSMDiscoveryError("Place provider returned an invalid result list.")
    return response[:3]


def _query_for_bbox(bbox: tuple[float, float, float, float]) -> str:
    west, south, east, north = bbox
    # Bbox and count are bounded above; only highway ways with returned geometry are requested.
    return f'[out:json][timeout:15];way["highway"]({south},{west},{north},{east});out body geom 100;'


def _query_for_road(query: str, center: tuple[float, float]) -> str:
    lat, lon = center
    safe = re.sub(r"[^\w .-]", " ", query, flags=re.UNICODE).strip()[:80]
    reference = re.search(r"\b(NH|SH|MDR|ODR)\s*-?\s*(\d+[A-Z]?)\b", safe, flags=re.IGNORECASE)
    if reference:
        escaped = re.escape(reference.group(1)) + "[- ]?" + re.escape(reference.group(2))
    else:
        parts = []
        for token in safe.split():
            if token.isalpha() and 1 < len(token) <= 3:
                parts.append("[ ._-]*".join(re.escape(char) for char in token))
            else:
                parts.append(re.escape(token))
        escaped = "[ ._-]*".join(parts)
    south, west, north, east = lat - 0.01, lon - 0.01, lat + 0.01, lon + 0.01
    return (
        f'[out:json][timeout:15];(way["highway"]["name"~"{escaped}",i]'
        f'({south},{west},{north},{east});way["highway"]["ref"~"{escaped}",i]'
        f'({south},{west},{north},{east}););out body geom 100;'
    )


def _road_search_text(query: str, place: dict) -> str:
    """Keep requested road/ref tokens while removing only geocoder locality tokens."""
    reference = re.search(r"\b(?:NH|SH|MDR|ODR)\s*-?\s*\d+[A-Z]?\b", query, flags=re.IGNORECASE)
    if reference:
        return reference.group(0)

    address = place.get("address") if isinstance(place.get("address"), dict) else {}
    locality_keys = {
        "city", "town", "village", "municipality", "county", "state", "country",
        "country_code", "postcode", "suburb", "neighbourhood", "district",
        "borough", "city_district", "hamlet", "island",
    }
    locality_tokens = {
        token
        for key, value in address.items()
        if key in locality_keys
        for token in re.findall(r"[a-z0-9]+", str(value).casefold())
    }
    tokens = re.findall(r"[\w]+(?:[-'][\w]+)*", query, flags=re.UNICODE)
    return " ".join(
        token for token in tokens
        if token.casefold() not in locality_tokens and token.casefold() not in {"india", "in"}
    )


def _features(overpass_data: dict, bounds=None) -> tuple[list[dict], dict[str, int]]:
    elements = overpass_data.get("elements") if isinstance(overpass_data, dict) else None
    if not isinstance(elements, list):
        raise OSMDiscoveryError("Road provider returned an invalid feature collection.")
    result = []
    seen = set()
    quality = {
        "elements_examined": 0,
        "valid_candidate": 0,
        "valid_incomplete_metadata": 0,
        "needs_review": 0,
        "invalid_geometry": 0,
        "duplicate": 0,
        "outside_requested_area": 0,
    }
    for item in elements[:500]:
        if not isinstance(item, dict) or item.get("type") not in {"way", "relation"}:
            continue
        quality["elements_examined"] += 1
        tags = item.get("tags") if isinstance(item.get("tags"), dict) else {}
        points = item.get("geometry")
        if not isinstance(points, list) or len(points) < 2:
            quality["invalid_geometry"] += 1
            continue
        coords = []
        valid = True
        for point in points:
            try:
                lon, lat = float(point["lon"]), float(point["lat"])
            except (KeyError, TypeError, ValueError):
                valid = False
                break
            if not (math.isfinite(lon) and math.isfinite(lat) and 68 <= lon <= 98 and 6 <= lat <= 36):
                valid = False
                break
            coords.append([lon, lat])
        osm_type, osm_id = str(item.get("type")), item.get("id")
        if not valid or not isinstance(osm_id, int) or osm_id <= 0:
            quality["invalid_geometry"] += 1
            continue
        if len(coords) > 10000:
            quality["invalid_geometry"] += 1
            continue
        if any(coords[index] == coords[index - 1] for index in range(1, len(coords))):
            quality["invalid_geometry"] += 1
            continue
        total_length_m = 0.0
        max_edge_m = 0.0
        for (lon1, lat1), (lon2, lat2) in zip(coords, coords[1:]):
            phi1, phi2 = math.radians(lat1), math.radians(lat2)
            d_phi, d_lambda = phi2 - phi1, math.radians(lon2 - lon1)
            hav = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
            edge_m = 6_371_008.8 * 2 * math.asin(min(1.0, math.sqrt(hav)))
            total_length_m += edge_m
            max_edge_m = max(max_edge_m, edge_m)
        if total_length_m <= 0.0:
            quality["invalid_geometry"] += 1
            continue
        key = (osm_type, osm_id)
        if key in seen:
            quality["duplicate"] += 1
            continue
        seen.add(key)
        geometry_bbox = [
            min(point[0] for point in coords), min(point[1] for point in coords),
            max(point[0] for point in coords), max(point[1] for point in coords),
        ]
        source_bounds = item.get("bounds") if isinstance(item.get("bounds"), dict) else {}
        try:
            element_bbox = [
                float(source_bounds["minlon"]), float(source_bounds["minlat"]),
                float(source_bounds["maxlon"]), float(source_bounds["maxlat"]),
            ]
            if not all(math.isfinite(value) for value in element_bbox):
                element_bbox = geometry_bbox
        except (KeyError, TypeError, ValueError):
            element_bbox = geometry_bbox
        if bounds is not None:
            west, south, east, north = bounds
            if geometry_bbox[2] < west or geometry_bbox[0] > east or geometry_bbox[3] < south or geometry_bbox[1] > north:
                quality["outside_requested_area"] += 1
                continue
        name = str(tags.get("name", ""))[:255]
        ref = str(tags.get("ref", ""))[:128]
        highway = str(tags.get("highway", ""))[:64]
        warnings = []
        if not name and not ref:
            warnings.append("missing_name_and_ref")
        if not highway:
            warnings.append("missing_highway_classification")
        if not tags.get("surface"):
            warnings.append("missing_surface_metadata")
        if total_length_m < 0.5:
            warnings.append("very_short_geometry")
        if max_edge_m > 20_000:
            warnings.append("implausible_coordinate_jump")
        if not highway or total_length_m < 0.5 or max_edge_m > 20_000:
            quality_status = "needs_review"
            quality["needs_review"] += 1
        elif warnings:
            quality_status = "valid_incomplete_metadata"
            quality["valid_incomplete_metadata"] += 1
        else:
            quality_status = "valid_candidate"
            quality["valid_candidate"] += 1
        raw_tags = {
            str(tag_key)[:128]: str(tag_value)[:512]
            for tag_key, tag_value in list(tags.items())[:100]
            if isinstance(tag_key, str) and isinstance(tag_value, (str, int, float, bool))
        }
        element_timestamp = item.get("timestamp")
        props = {
            "osm_type": osm_type,
            "osm_id": osm_id,
            "osm_identifier": f"{osm_type}/{osm_id}",
            "osm_version": item.get("version") if isinstance(item.get("version"), int) else None,
            "osm_element_timestamp": str(element_timestamp)[:64] if element_timestamp else None,
            "srams_road_id": None,
            "srams_segment_id": None,
            "name": name,
            "ref": ref,
            "highway": highway,
            "surface": str(tags.get("surface", ""))[:64],
            "access": str(tags.get("access", ""))[:64],
            "oneway": str(tags.get("oneway", ""))[:16],
            "osm_tags": raw_tags,
            "osm_bbox": element_bbox,
            "geometry_bbox": geometry_bbox,
            "geometry_srid": 4326,
            "validation_status": quality_status,
            "validation_warnings": warnings,
        }
        result.append({"type": "Feature", "id": f"osm:{osm_type}:{osm_id}", "geometry": {"type": "LineString", "coordinates": coords}, "properties": props})
        if len(result) >= _MAX_FEATURES:
            break
    return result, quality


def discover_roads(
    *,
    query: str = "",
    bbox=None,
    geocoder_url: str,
    overpass_url: str,
    user_agent: str,
    timeout: float = 12.0,
) -> dict:
    """Search one Indian place/road or a small viewport; no results are persisted."""
    global _last_request
    query = str(query or "").strip()
    if len(query) > 120:
        raise OSMDiscoveryError("Search text must be 120 characters or fewer.")
    if bbox is not None:
        bounds = _bounded_bbox(bbox)
        cache_key = ("bbox", bounds, overpass_url)
        overpass_query = _query_for_bbox(bounds)
        places = []
    elif len(query) >= 2:
        cache_key = ("query", query.casefold(), geocoder_url, overpass_url)
        places = None
        overpass_query = None
    else:
        raise OSMDiscoveryError("Provide a search term or a bounded viewport.")

    now = time.monotonic()
    with _lock:
        cached = _cache.get(cache_key)
        if cached and now - cached[0] < _CACHE_TTL:
            _cache.move_to_end(cache_key)
            return {**cached[1], "cached": True}
        wait = max(0.0, 1.0 - (now - _last_request))
        if wait:
            time.sleep(wait)
        try:
            if places is None:
                places = _geocode(query, geocoder_url=geocoder_url, user_agent=user_agent, timeout=timeout)
                if not places:
                    result = {"type": "FeatureCollection", "features": [], "places": [], "source": "osm_hosted_api", "cached": False, "validation_summary": {"elements_examined": 0, "valid_candidate": 0, "valid_incomplete_metadata": 0, "needs_review": 0, "invalid_geometry": 0, "duplicate": 0, "outside_requested_area": 0}}
                    _cache[cache_key] = (time.monotonic(), result)
                    return result
                place = places[0]
                lat, lon = float(place["lat"]), float(place["lon"])
                if not (math.isfinite(lat) and math.isfinite(lon) and 6 <= lat <= 36 and 68 <= lon <= 98):
                    raise OSMDiscoveryError("Place provider returned coordinates outside India.")
                # Limit a place result to a ~2km neighborhood, not an entire state/country.
                bounds = _bounded_bbox((lon - 0.01, lat - 0.01, lon + 0.01, lat + 0.01))
                road_search = _road_search_text(query, place)
                overpass_query = _query_for_road(road_search, (lat, lon)) if road_search else _query_for_bbox(bounds)
            road_data = _fetch_json(overpass_url, {}, timeout=timeout, user_agent=user_agent, post_body=overpass_query)
            features, validation_summary = _features(road_data, bounds=bounds)
        except OSMDiscoveryError:
            raise
        except Exception as exc:
            raise OSMDiscoveryError("OSM discovery provider is unavailable or returned an incomplete response.") from exc
        finally:
            _last_request = time.monotonic()

        if bbox is not None:
            ranking_center = ((bounds[1] + bounds[3]) / 2, (bounds[0] + bounds[2]) / 2)
        elif places:
            ranking_center = (float(places[0]["lat"]), float(places[0]["lon"]))
        else:
            ranking_center = None
        if query:
            normalized = re.sub(r"[^a-z0-9]", "", query.casefold())
            features.sort(key=lambda f: (
                0 if normalized and normalized in re.sub(r"[^a-z0-9]", "", (f["properties"]["name"] + f" {f['properties']['ref']}").casefold()) else 1,
                min(((coord[1] - ranking_center[0]) ** 2 + (coord[0] - ranking_center[1]) ** 2 for coord in f["geometry"]["coordinates"]), default=float("inf")) if ranking_center else 0,
                {"motorway": 0, "trunk": 1, "primary": 2, "secondary": 3, "tertiary": 4}.get(f["properties"]["highway"], 5),
                f["properties"]["osm_id"],
            ))
        hosted = "api.overpass.ch" in overpass_url.casefold()
        provider_name = (
            "overpass.ch" if hosted else
            "public_overpass" if "overpass-api.de" in overpass_url.casefold() else
            "configured_overpass"
        )
        osm_meta = road_data.get("osm3s", {}) if isinstance(road_data, dict) else {}
        result = {
            "type": "FeatureCollection",
            "features": features,
            "places": [{"display_name": str(p.get("display_name", ""))[:300], "lat": p.get("lat"), "lon": p.get("lon"), "osm_type": p.get("osm_type"), "osm_id": p.get("osm_id")} for p in (places or [])],
            "source": provider_name,
            "provider": provider_name,
            "osm_data_timestamp": osm_meta.get("timestamp_osm_base") if isinstance(osm_meta, dict) else None,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "validation_summary": validation_summary,
            "attribution": "© OpenStreetMap contributors",
            "srams_assets_created": False,
            "cached": False,
            "bbox": list(bounds),
        }
        _cache[cache_key] = (time.monotonic(), result)
        _cache.move_to_end(cache_key)
        while len(_cache) > _CACHE_LIMIT:
            _cache.popitem(last=False)
        return result
