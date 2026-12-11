import json
from urllib.error import HTTPError
from urllib.parse import parse_qs

import pytest

from app.gis import osm_road_discovery as discovery


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, limit):
        return self.payload[:limit]


def _reset_cache(monkeypatch):
    monkeypatch.setattr(discovery, "_cache", discovery.OrderedDict())
    monkeypatch.setattr(discovery, "_last_request", 0.0)
    monkeypatch.setattr(discovery.time, "sleep", lambda _seconds: None)


def test_bbox_query_is_india_bounded_and_limited():
    assert discovery._bounded_bbox((73.8, 18.4, 73.9, 18.5)) == (73.8, 18.4, 73.9, 18.5)
    with pytest.raises(discovery.OSMDiscoveryError, match="inside India"):
        discovery._bounded_bbox((10, 10, 11, 11))
    with pytest.raises(discovery.OSMDiscoveryError, match="too large"):
        discovery._bounded_bbox((73, 18, 75, 20))


def test_osm_elements_map_to_geometry_with_separate_external_and_srams_ids(monkeypatch):
    _reset_cache(monkeypatch)
    responses = [
        json.dumps([{"lat": "18.52", "lon": "73.85", "display_name": "Pune, India", "osm_type": "relation", "osm_id": 9}]).encode(),
        json.dumps({"elements": [{"type": "way", "id": 123456, "tags": {"name": "MG Road", "ref": "NH 48", "highway": "primary", "surface": "asphalt"}, "geometry": [{"lat": 18.52, "lon": 73.85}, {"lat": 18.53, "lon": 73.86}]}]}).encode(),
    ]
    requests = []

    def fake_urlopen(request, timeout):
        requests.append(request)
        return _Response(responses.pop(0))

    monkeypatch.setattr(discovery, "urlopen", fake_urlopen)
    result = discovery.discover_roads(query="MG Road Pune", geocoder_url="https://geo.test/search", overpass_url="https://roads.test/api", user_agent="SRAMS-test", timeout=1)
    feature = result["features"][0]
    assert feature["geometry"]["coordinates"] == [[73.85, 18.52], [73.86, 18.53]]
    assert feature["properties"]["osm_identifier"] == "way/123456"
    assert feature["properties"]["srams_road_id"] is None
    assert feature["properties"]["srams_segment_id"] is None
    assert result["places"][0]["display_name"] == "Pune, India"
    assert result["srams_assets_created"] is False
    assert result["provider"] == "configured_overpass"
    assert requests[0].get_method() == "GET" and requests[1].get_method() == "POST"


def test_hosted_overpass_post_uses_documented_form_encoded_data_field(monkeypatch):
    captured = []
    query = '[out:json][timeout:15];way["highway"](18.4,73.8,18.5,73.9);out body geom 100;'

    def fake_urlopen(request, timeout):
        captured.append(request)
        assert timeout == 12
        return _Response(b'{"elements":[]}')

    monkeypatch.setattr(discovery, "urlopen", fake_urlopen)
    result = discovery._fetch_json(
        "https://api.overpass.ch/v1/test-key/interpreter",
        {},
        timeout=12,
        user_agent="SRAMS-test",
        post_body=query,
    )

    assert result == {"elements": []}
    request = captured[0]
    assert request.get_method() == "POST"
    assert request.full_url == "https://api.overpass.ch/v1/test-key/interpreter"
    assert request.get_header("Content-type") == "application/x-www-form-urlencoded; charset=utf-8"
    assert parse_qs(request.data.decode("utf-8")) == {"data": [query]}


def test_feature_contract_preserves_osm_provenance_and_classifies_quality():
    elements = [
        {"type": "way", "id": 41, "version": 7, "timestamp": "2026-12-10T12:00:00Z", "bounds": {"minlon": 73.8, "minlat": 18.4, "maxlon": 73.82, "maxlat": 18.42}, "tags": {"name": "Sample Road", "ref": "SH 1", "highway": "primary", "oneway": "yes", "surface": "asphalt", "lanes": "2"}, "geometry": [{"lon": 73.8, "lat": 18.4}, {"lon": 73.81, "lat": 18.41}]},
        {"type": "way", "id": 41, "tags": {"name": "duplicate spelling"}, "geometry": [{"lon": 73.8, "lat": 18.4}, {"lon": 73.81, "lat": 18.41}]},
        {"type": "way", "id": 42, "tags": {"highway": "residential"}, "geometry": [{"lon": 73.8, "lat": 18.4}, {"lon": 73.801, "lat": 18.401}]},
        {"type": "way", "id": 43, "tags": {"name": "bad repeated coordinate", "highway": "residential"}, "geometry": [{"lon": 73.8, "lat": 18.4}, {"lon": 73.8, "lat": 18.4}]},
        {"type": "way", "id": 44, "tags": {"name": "outside", "highway": "residential"}, "geometry": [{"lon": 74.2, "lat": 18.8}, {"lon": 74.21, "lat": 18.81}]},
    ]

    features, summary = discovery._features({"elements": elements}, bounds=(73.79, 18.39, 73.83, 18.43))

    assert len(features) == 2
    by_id = {feature["properties"]["osm_id"]: feature for feature in features}
    props = by_id[41]["properties"]
    assert props["osm_identifier"] == "way/41"
    assert props["osm_version"] == 7
    assert props["osm_element_timestamp"] == "2026-12-10T12:00:00Z"
    assert props["oneway"] == "yes"
    assert props["osm_tags"]["lanes"] == "2"
    assert props["osm_bbox"] == [73.8, 18.4, 73.82, 18.42]
    assert props["geometry_srid"] == 4326
    assert props["validation_status"] == "valid_candidate"
    assert by_id[42]["properties"]["validation_status"] == "valid_incomplete_metadata"
    assert summary == {
        "elements_examined": 5,
        "valid_candidate": 1,
        "valid_incomplete_metadata": 1,
        "needs_review": 0,
        "invalid_geometry": 1,
        "duplicate": 1,
        "outside_requested_area": 1,
    }


def test_malformed_geometry_and_oversized_response_are_rejected_or_skipped(monkeypatch):
    _reset_cache(monkeypatch)
    payload = {"elements": [
        {"type": "way", "id": 1, "tags": {"highway": "residential"}, "geometry": [{"lat": "nan", "lon": 0}, {"lat": 1, "lon": 1}]},
        {"type": "way", "id": 2, "tags": {"highway": "residential"}, "geometry": [{"lat": 1, "lon": 1}]},
    ]}
    monkeypatch.setattr(discovery, "urlopen", lambda *_a, **_k: _Response(json.dumps(payload).encode()))
    result = discovery.discover_roads(bbox=(73.8, 18.4, 73.9, 18.5), geocoder_url="https://geo.test", overpass_url="https://roads.test", user_agent="test")
    assert result["features"] == []

    monkeypatch.setattr(discovery, "_cache", discovery.OrderedDict())
    monkeypatch.setattr(discovery, "urlopen", lambda *_a, **_k: _Response(b"{" * (discovery._MAX_RESPONSE_BYTES + 1)))
    with pytest.raises(discovery.OSMDiscoveryError, match="size limit"):
        discovery.discover_roads(bbox=(73.7, 18.4, 73.8, 18.5), geocoder_url="https://geo.test", overpass_url="https://roads.test", user_agent="test")


def test_provider_cache_avoids_repeated_calls_and_errors_do_not_fake_data(monkeypatch):
    _reset_cache(monkeypatch)
    called = []

    def fake_urlopen(request, timeout):
        called.append(request)
        return _Response(b'{"elements":[]}')

    monkeypatch.setattr(discovery, "urlopen", fake_urlopen)
    kwargs = dict(bbox=(73.8, 18.4, 73.9, 18.5), geocoder_url="https://geo.test", overpass_url="https://roads.test", user_agent="test")
    first = discovery.discover_roads(**kwargs)
    second = discovery.discover_roads(**kwargs)
    assert first["features"] == [] and second["cached"] is True
    assert len(called) == 1

    monkeypatch.setattr(discovery, "_cache", discovery.OrderedDict())
    monkeypatch.setattr(discovery, "urlopen", lambda *_a, **_k: (_ for _ in ()).throw(TimeoutError()))
    with pytest.raises(discovery.OSMDiscoveryError, match="unavailable"):
        discovery.discover_roads(bbox=(73.6, 18.4, 73.7, 18.5), geocoder_url="https://geo.test", overpass_url="https://roads.test", user_agent="test")


def test_text_relevance_ranks_matching_road_ahead_of_other_viewport_roads(monkeypatch):
    _reset_cache(monkeypatch)
    replies = [
        _Response(b'[{"lat":"18.52","lon":"73.85","display_name":"Pune","osm_type":"relation","osm_id":9}]'),
        _Response(json.dumps({"elements": [
            {"type":"way","id":1,"tags":{"name":"Other Street","highway":"residential"},"geometry":[{"lat":18.52,"lon":73.85},{"lat":18.521,"lon":73.851}]},
            {"type":"way","id":2,"tags":{"name":"MG Road","highway":"primary"},"geometry":[{"lat":18.52,"lon":73.85},{"lat":18.521,"lon":73.851}]},
        ]}).encode()),
    ]
    monkeypatch.setattr(discovery, "urlopen", lambda *_a, **_k: replies.pop(0))
    result = discovery.discover_roads(query="MG Road Pune", geocoder_url="https://geo.test", overpass_url="https://roads.test", user_agent="test")
    assert result["features"][0]["properties"]["name"] == "MG Road"


def test_transient_provider_rate_limit_is_retried_once(monkeypatch):
    _reset_cache(monkeypatch)
    calls = []

    def fake_urlopen(_request, timeout):
        calls.append(timeout)
        if len(calls) == 1:
            raise HTTPError("https://roads.test", 429, "limited", {}, None)
        return _Response(b'{"elements":[]}')

    monkeypatch.setattr(discovery, "urlopen", fake_urlopen)
    monkeypatch.setattr(discovery.time, "sleep", lambda _seconds: None)
    result = discovery.discover_roads(bbox=(73.8, 18.4, 73.9, 18.5), geocoder_url="https://geo.test", overpass_url="https://roads.test", user_agent="test")
    assert result["features"] == []
    assert len(calls) == 2


def test_road_query_preserves_requested_name_and_ignores_geocoder_locality_words():
    place = {
        "display_name": "FC Road, Deccan Gymkhana, Pune, Maharashtra, India",
        "name": "FC Road",
        "address": {
            "road": "Gopal Krushna Gokhale Path",
            "suburb": "Deccan Gymkhana",
            "city": "Pune",
            "state": "Maharashtra",
            "country": "India",
        },
    }
    assert discovery._road_search_text("FC Road Pune", place) == "FC Road"
    assert discovery._road_search_text("Marine Drive Mumbai", {
        "address": {"road": "Marine Drive", "county": "Mumbai City District", "country": "India"}
    }) == "Marine Drive"


def test_highway_reference_query_matches_optional_spacing_and_hyphen():
    query = discovery._query_for_road("NH 48", (18.9, 73.2))
    assert '"ref"~"NH[- ]?48"' in query


def test_abbreviated_road_names_allow_osm_punctuation_and_spaces():
    query = discovery._query_for_road("FC Road", (18.52, 73.84))
    assert query.startswith('[out:json][timeout:15];(way[')
    assert '"name"~"F[ ._-]*C[ ._-]*Road"' in query
    assert '"ref"~"F[ ._-]*C[ ._-]*Road"' in query
    assert ');out body geom 100;' in query
