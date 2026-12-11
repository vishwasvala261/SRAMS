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
    data = urlencode(params).encode("utf-8") if post_body is None else post_body.encode("utf-8")
    request = Request(
        url if post_body is not None else f"{url}?{data.decode('utf-8')}",
        data=data if post_body is not None else None,
        headers={"Accept": "application/json", "User-Agent": user_agent},
        method="POST" if post_body is not None else "GET",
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
    escaped = re.escape(safe).replace("/", "\\/")
    south, west, north, east = lat - 0.01, lon - 0.01, lat + 0.01, lon + 0.01
    return (
        f'[out:json][timeout:15];way["highway"]["name"~"{escaped}",i]'
        f'({south},{west},{north},{east});way["highway"]["ref"~"{escaped}",i]'
        f'({south},{west},{north},{east});out body geom 100;'
    )


def _features(overpass_data: dict) -> list[dict]:
    elements = overpass_data.get("elements") if isinstance(overpass_data, dict) else None
    if not isinstance(elements, list):
        raise OSMDiscoveryError("Road provider returned an invalid feature collection.")
    result = []
    seen = set()
    for item in elements[:500]:
        if not isinstance(item, dict) or item.get("type") not in {"way", "relation"}:
            continue
        tags = item.get("tags") if isinstance(item.get("tags"), dict) else {}
        points = item.get("geometry")
        if not isinstance(points, list) or len(points) < 2:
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
            continue
        key = (osm_type, osm_id)
        if key in seen:
            continue
        seen.add(key)
        props = {
            "osm_type": osm_type,
            "osm_id": osm_id,
            "osm_identifier": f"{osm_type}/{osm_id}",
            "srams_road_id": None,
            "srams_segment_id": None,
            "name": str(tags.get("name", ""))[:255],
            "ref": str(tags.get("ref", ""))[:128],
            "highway": str(tags.get("highway", ""))[:64],
            "surface": str(tags.get("surface", ""))[:64],
            "access": str(tags.get("access", ""))[:64],
        }
        result.append({"type": "Feature", "id": f"osm:{osm_type}:{osm_id}", "geometry": {"type": "LineString", "coordinates": coords}, "properties": props})
        if len(result) >= _MAX_FEATURES:
            break
    return result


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
                    result = {"type": "FeatureCollection", "features": [], "places": [], "source": "osm_hosted_api", "cached": False}
                    _cache[cache_key] = (time.monotonic(), result)
                    return result
                place = places[0]
                lat, lon = float(place["lat"]), float(place["lon"])
                if not (math.isfinite(lat) and math.isfinite(lon) and 6 <= lat <= 36 and 68 <= lon <= 98):
                    raise OSMDiscoveryError("Place provider returned coordinates outside India.")
                # Limit a place result to a ~2km neighborhood, not an entire state/country.
                bounds = _bounded_bbox((lon - 0.01, lat - 0.01, lon + 0.01, lat + 0.01))
                place_tokens = set(re.findall(r"[a-z0-9]+", str(place.get("display_name", "")).casefold()))
                query_tokens = [token for token in re.findall(r"[a-z0-9]+", query.casefold()) if token not in place_tokens and token not in {"in", "india"}]
                overpass_query = _query_for_road(" ".join(query_tokens), (lat, lon)) if query_tokens else _query_for_bbox(bounds)
            road_data = _fetch_json(overpass_url, {}, timeout=timeout, user_agent=user_agent, post_body=overpass_query)
            features = _features(road_data)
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
        result = {
            "type": "FeatureCollection",
            "features": features,
            "places": [{"display_name": str(p.get("display_name", ""))[:300], "lat": p.get("lat"), "lon": p.get("lon"), "osm_type": p.get("osm_type"), "osm_id": p.get("osm_id")} for p in (places or [])],
            "source": "osm_hosted_api",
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
