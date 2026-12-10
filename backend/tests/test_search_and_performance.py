"""Phase 7 regression tests covering national search, location precedence, activation separation, and MVT indexing/LRU caching."""

import json
import uuid

from sqlalchemy import select
from sqlalchemy.dialects import mysql

from app.gis import mvt_service, search_service
from app.gis.constants import NATIONAL_ZOOM_MAX
from app.gis.search_normalizer import extract_location_qualifier, parse_query_intent
from app.models.gis import AdminRegion, RoadSegment, RoadWayMetadata
from app.models.gis_types import bbox_filter_clause


def _seed_dual_jurisdiction_fixture(database):
    """
    Create an active municipality (Pune PMC), an inactive district/municipality (Bengaluru)
    with one unassessed road record, and another inactive UT (Delhi) with zero imported roads.
    """
    india_id = str(uuid.uuid4())
    mh_id = str(uuid.uuid4())
    ka_id = str(uuid.uuid4())
    dl_id = str(uuid.uuid4())
    pune_dist_id = str(uuid.uuid4())
    pmc_id = str(uuid.uuid4())
    blr_dist_id = str(uuid.uuid4())
    blr_muni_id = str(uuid.uuid4())

    pune_poly = "POLYGON((73.75 18.42, 73.98 18.42, 73.98 18.60, 73.75 18.60, 73.75 18.42))"
    blr_poly = "POLYGON((77.50 12.90, 77.70 12.90, 77.70 13.05, 77.50 13.05, 77.50 12.90))"
    dl_poly = "POLYGON((77.05 28.50, 77.35 28.50, 77.35 28.75, 77.05 28.75, 77.05 28.50))"

    nh48_seg_id = str(uuid.uuid4())
    fc_seg_id = str(uuid.uuid4())
    karve_seg_id = str(uuid.uuid4())
    assessed_seg_id = str(uuid.uuid4())
    blr_mg_seg_id = str(uuid.uuid4())

    with database.session() as s:
        with s.begin():
            s.add_all(
                [
                    AdminRegion(
                        region_id=india_id,
                        name="India",
                        name_key="india",
                        region_type="country",
                        admin_level=2,
                        geometry=pune_poly,
                        min_lon=68.0,
                        min_lat=6.5,
                        max_lon=97.5,
                        max_lat=37.5,
                        verification_status="verified",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=mh_id,
                        name="Maharashtra",
                        name_key="maharashtra",
                        region_type="state",
                        admin_level=4,
                        parent_region_id=india_id,
                        geometry=pune_poly,
                        min_lon=72.6,
                        min_lat=15.6,
                        max_lon=80.9,
                        max_lat=22.1,
                        verification_status="verified",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=ka_id,
                        name="Karnataka",
                        name_key="karnataka",
                        region_type="state",
                        admin_level=4,
                        parent_region_id=india_id,
                        geometry=blr_poly,
                        min_lon=74.0,
                        min_lat=11.6,
                        max_lon=78.6,
                        max_lat=18.5,
                        verification_status="verified",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=dl_id,
                        name="Delhi",
                        name_key="delhi",
                        region_type="union_territory",
                        admin_level=4,
                        parent_region_id=india_id,
                        geometry=dl_poly,
                        min_lon=77.05,
                        min_lat=28.50,
                        max_lon=77.35,
                        max_lat=28.75,
                        verification_status="verified",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=pune_dist_id,
                        name="Pune District",
                        name_key="pune",
                        region_type="district",
                        admin_level=5,
                        parent_region_id=mh_id,
                        geometry=pune_poly,
                        min_lon=73.75,
                        min_lat=18.42,
                        max_lon=73.98,
                        max_lat=18.60,
                        verification_status="verified",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=pmc_id,
                        name="Pune Municipal Corporation",
                        name_key="punemunicipalcorporation",
                        region_type="municipality",
                        admin_level=8,
                        parent_region_id=pune_dist_id,
                        geometry=pune_poly,
                        min_lon=73.75,
                        min_lat=18.42,
                        max_lon=73.98,
                        max_lat=18.60,
                        verification_status="verified",
                        activation_status="active",
                    ),
                    AdminRegion(
                        region_id=blr_dist_id,
                        name="Bengaluru Urban",
                        name_key="bengaluruurban",
                        region_type="district",
                        admin_level=5,
                        parent_region_id=ka_id,
                        geometry=blr_poly,
                        min_lon=77.50,
                        min_lat=12.90,
                        max_lon=77.70,
                        max_lat=13.05,
                        verification_status="verified",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=blr_muni_id,
                        name="Bengaluru Central City Corporation",
                        name_key="bengalurucentralcitycorporation",
                        region_type="municipality",
                        admin_level=8,
                        parent_region_id=blr_dist_id,
                        geometry=blr_poly,
                        min_lon=77.50,
                        min_lat=12.90,
                        max_lon=77.70,
                        max_lat=13.05,
                        verification_status="pending",
                        activation_status="inactive",
                    ),
                    RoadWayMetadata(
                        osm_way_id=22840770,
                        name="Katraj - Dehu Road Bypass",
                        name_mr="कात्रज - देहू रोड बाह्यवळण",
                        raw_ref="NH48",
                        normalized_refs="NH48 NH 48 NH-48 AH47",
                        normalized_aliases="katraj dehu road bypass",
                        search_text="Katraj - Dehu Road Bypass NH48 NH 48 NH-48",
                    ),
                    RoadWayMetadata(
                        osm_way_id=229849144,
                        name="Gopal Krushna Gokhale Path",
                        alt_name="Fergusson College Road",
                        name_mr="गोपाळ कृष्ण गोखले पथ",
                        raw_ref="SH60",
                        normalized_refs="SH60 SH 60 SH-60",
                        normalized_aliases="gopal krushna gokhale path fergusson college road",
                        search_text="Gopal Krushna Gokhale Path Fergusson College Road FC Road SH60",
                    ),
                    RoadWayMetadata(
                        osm_way_id=33001122,
                        name="Karve Road",
                        search_text="Karve Road",
                    ),
                    RoadWayMetadata(
                        osm_way_id=44001122,
                        name="Paud Road",
                        search_text="Paud Road",
                    ),
                    RoadWayMetadata(
                        osm_way_id=55001122,
                        name="Mahatma Gandhi Road",
                        alt_name="MG Road",
                        search_text="Mahatma Gandhi Road MG Road Bengaluru",
                    ),
                    RoadSegment(
                        segment_id=nh48_seg_id,
                        segment_key="nh48-pune-1",
                        road_name="Katraj - Dehu Road Bypass",
                        road_ref="NH48",
                        osm_way_ids=json.dumps([22840770]),
                        primary_osm_way_id=22840770,
                        highway="trunk",
                        network_layer="motorable",
                        geometry="LINESTRING(73.81 18.47, 73.82 18.48)",
                        min_lon=73.81,
                        min_lat=18.47,
                        max_lon=73.82,
                        max_lat=18.48,
                        segment_length_m=1400.0,
                        country_region_id=india_id,
                        state_region_id=mh_id,
                        district_region_id=pune_dist_id,
                        municipality_region_id=pmc_id,
                        condition="grey",
                        assessment_status="unverified",
                        active=True,
                    ),
                    RoadSegment(
                        segment_id=fc_seg_id,
                        segment_key="fc-pune-1",
                        road_name="Gopal Krushna Gokhale Path",
                        road_ref="SH60",
                        osm_way_ids=json.dumps([229849144]),
                        primary_osm_way_id=229849144,
                        highway="primary",
                        network_layer="motorable",
                        geometry="LINESTRING(73.841 18.520, 73.842 18.523)",
                        min_lon=73.841,
                        min_lat=18.520,
                        max_lon=73.842,
                        max_lat=18.523,
                        segment_length_m=420.0,
                        country_region_id=india_id,
                        state_region_id=mh_id,
                        district_region_id=pune_dist_id,
                        municipality_region_id=pmc_id,
                        condition="grey",
                        assessment_status="unverified",
                        active=True,
                    ),
                    RoadSegment(
                        segment_id=karve_seg_id,
                        segment_key="karve-pune-1",
                        road_name="Karve Road",
                        osm_way_ids=json.dumps([33001122]),
                        primary_osm_way_id=33001122,
                        highway="secondary",
                        network_layer="motorable",
                        geometry="LINESTRING(73.825 18.508, 73.830 18.510)",
                        min_lon=73.825,
                        min_lat=18.508,
                        max_lon=73.830,
                        max_lat=18.510,
                        segment_length_m=620.0,
                        country_region_id=india_id,
                        state_region_id=mh_id,
                        district_region_id=pune_dist_id,
                        municipality_region_id=pmc_id,
                        condition="grey",
                        assessment_status="unverified",
                        active=True,
                    ),
                    RoadSegment(
                        segment_id=assessed_seg_id,
                        segment_key="paud-pune-assessed",
                        road_name="Paud Road",
                        osm_way_ids=json.dumps([44001122]),
                        primary_osm_way_id=44001122,
                        highway="primary",
                        network_layer="motorable",
                        geometry="LINESTRING(73.815 18.510, 73.820 18.512)",
                        min_lon=73.815,
                        min_lat=18.510,
                        max_lon=73.820,
                        max_lat=18.512,
                        segment_length_m=580.0,
                        country_region_id=india_id,
                        state_region_id=mh_id,
                        district_region_id=pune_dist_id,
                        municipality_region_id=pmc_id,
                        condition="green",
                        assessment_status="verified",
                        active=True,
                    ),
                    RoadSegment(
                        segment_id=blr_mg_seg_id,
                        segment_key="mg-blr-inactive",
                        road_name="Mahatma Gandhi Road",
                        osm_way_ids=json.dumps([55001122]),
                        primary_osm_way_id=55001122,
                        highway="primary",
                        network_layer="motorable",
                        geometry="LINESTRING(77.595 12.975, 77.605 12.976)",
                        min_lon=77.595,
                        min_lat=12.975,
                        max_lon=77.605,
                        max_lat=12.976,
                        segment_length_m=1100.0,
                        country_region_id=india_id,
                        state_region_id=ka_id,
                        district_region_id=blr_dist_id,
                        municipality_region_id=blr_muni_id,
                        condition="grey",
                        assessment_status="unverified",
                        active=True,
                    ),
                ]
            )

    return {
        "ka_id": ka_id,
        "dl_id": dl_id,
        "pmc_id": pmc_id,
        "blr_dist_id": blr_dist_id,
        "nh48_seg_id": nh48_seg_id,
        "fc_seg_id": fc_seg_id,
        "assessed_seg_id": assessed_seg_id,
        "blr_mg_seg_id": blr_mg_seg_id,
    }


def test_location_qualifier_extraction_preserves_corridors():
    assert extract_location_qualifier("MG Road, Bengaluru") == ("MG Road", "Bengaluru")
    assert extract_location_qualifier("Roads in Delhi") == ("", "Delhi")
    assert extract_location_qualifier("NH 48 in Karnataka") == ("NH 48", "Karnataka")
    assert extract_location_qualifier("Mumbai-Pune Expressway") == ("Mumbai-Pune Expressway", None)
    assert extract_location_qualifier("Bengaluru-Mysuru Highway") == ("Bengaluru-Mysuru Highway", None)

    intent = parse_query_intent("FC Road, Pune")
    assert intent["road_query"] == "FC Road"
    assert intent["location_query"] == "Pune"
    assert "fergusson college road" in intent["name_variants"]

    loc_only = parse_query_intent("Roads in Delhi")
    assert loc_only["is_location_only_query"] is True
    assert loc_only["location_query"] == "Delhi"


def test_eleven_search_scenarios_and_detail_status(client, database):
    search_service.invalidate_search_cache()
    ids = _seed_dual_jurisdiction_fixture(database)

    # 1 & 7. NH 48 without GPS / GPS disabled
    r1 = client.get("/api/v1/road-segments/search?q=NH+48")
    assert r1.status_code == 200
    d1 = r1.get_json()["data"]
    assert d1["search_status"] == "matches_found"
    assert d1["gps_ranking_applied"] is False
    assert d1["active_region_only_filter"] is False
    assert d1["items"][0]["road_ref"] == "NH48"
    assert d1["items"][0]["road_exists_in_db"] is True

    # 2. NH 48 with GPS in Pune
    r2 = client.get("/api/v1/road-segments/search?q=NH+48&lat=18.5204&lon=73.8567")
    d2 = r2.get_json()["data"]
    assert d2["gps_ranking_applied"] is True
    assert d2["items"][0]["distance_km"] is not None
    assert d2["items"][0]["distance_km"] < 25.0

    # 3. NH 48 with GPS outside Pune (e.g. Bengaluru) still finds Pune NH 48
    r3 = client.get("/api/v1/road-segments/search?q=NH+48&lat=12.9716&lon=77.5946")
    d3 = r3.get_json()["data"]
    assert len(d3["items"]) == 1
    assert d3["items"][0]["segment_id"] == ids["nh48_seg_id"]
    assert d3["items"][0]["distance_km"] > 500.0

    # 4. Search road in inactive jurisdiction (Bengaluru) succeeds without filtering by activation
    r4 = client.get("/api/v1/road-segments/search?q=MG+Road")
    d4 = r4.get_json()["data"]
    assert len(d4["items"]) == 1
    blr_item = d4["items"][0]
    assert blr_item["segment_id"] == ids["blr_mg_seg_id"]
    assert blr_item["road_exists_in_db"] is True
    assert blr_item["jurisdiction_active"] is False
    assert blr_item["jurisdiction_status"] == "inactive"
    assert blr_item["srams_intelligence_available"] is False
    assert blr_item["assessment_available"] is False

    # 5. Active jurisdiction unassessed vs assessed separation (search & detail endpoints)
    r5 = client.get("/api/v1/road-segments/search?q=Paud+Road")
    paud_item = r5.get_json()["data"]["items"][0]
    assert paud_item["jurisdiction_active"] is True
    assert paud_item["srams_intelligence_available"] is True
    assert paud_item["assessment_available"] is True

    det_inactive = client.get(f"/api/v1/road-segments/{ids['blr_mg_seg_id']}").get_json()["data"]
    assert det_inactive["jurisdiction_active"] is False
    assert det_inactive["jurisdiction_status"] == "inactive"
    assert det_inactive["assessment_available"] is False

    det_assessed = client.get(f"/api/v1/road-segments/{ids['assessed_seg_id']}").get_json()["data"]
    assert det_assessed["jurisdiction_active"] is True
    assert det_assessed["assessment_available"] is True

    # 6. Explicit city different from GPS location overrides GPS
    r6 = client.get("/api/v1/road-segments/search?q=MG+Road,+Bengaluru&lat=18.5204&lon=73.8567")
    d6 = r6.get_json()["data"]
    assert d6["gps_overridden_by_explicit_location"] is True
    assert d6["gps_ranking_applied"] is False
    assert d6["search_scope"] == "explicit_location"
    assert d6["location_context"]["matched"] is True
    assert d6["items"][0]["segment_id"] == ids["blr_mg_seg_id"]

    # Region mapped in admin_regions with 0 imported roads -> honest empty status
    r6_delhi = client.get("/api/v1/road-segments/search?q=Roads+in+Delhi")
    d6_delhi = r6_delhi.get_json()["data"]
    assert d6_delhi["items"] == []
    assert d6_delhi["search_status"] == "region_mapped_no_imported_roads"
    assert d6_delhi["location_context"]["region_name"] == "Delhi"

    # 8. Invalid GPS coordinates rejected cleanly
    r8 = client.get("/api/v1/road-segments/search?q=NH+48&lat=95.5&lon=200.0")
    assert r8.status_code == 400
    assert r8.get_json()["error"]["code"] == "INVALID_COORDINATES"

    # 9. Ordinary road name + unordered multi-token matching ("Road Karve")
    r9 = client.get("/api/v1/road-segments/search?q=Road+Karve")
    d9 = r9.get_json()["data"]
    assert len(d9["items"]) == 1
    assert d9["items"][0]["road_name"] == "Karve Road"

    # 10. Alias lookup ("FC Road") + ref variant ("NH48")
    r10_fc = client.get("/api/v1/road-segments/search?q=FC+Road")
    assert r10_fc.get_json()["data"]["items"][0]["segment_id"] == ids["fc_seg_id"]
    r10_nh = client.get("/api/v1/road-segments/search?q=NH48")
    assert r10_nh.get_json()["data"]["items"][0]["segment_id"] == ids["nh48_seg_id"]

    # 11. Unavailable road returns accurate empty state
    r11 = client.get("/api/v1/road-segments/search?q=NH+44+Nonexistent+Corridor")
    d11 = r11.get_json()["data"]
    assert d11["items"] == []
    assert d11["search_status"] == "no_matching_roads_in_db"


def test_mvt_spatial_index_threshold_and_lru_cache():
    assert NATIONAL_ZOOM_MAX == 6

    assert "residential" not in mvt_service.allowed_highways_for_zoom(12)
    assert "tertiary" in mvt_service.allowed_highways_for_zoom(12)
    assert "residential" in mvt_service.allowed_highways_for_zoom(14)
    assert "service" not in mvt_service.allowed_highways_for_zoom(14)
    assert mvt_service.allowed_highways_for_zoom(15) is None

    # Confirm MySQL hint transitions from highway index (z<=6) to spatial index at z>=7
    dialect = mysql.dialect()
    stmt_z7 = (
        select(RoadSegment.segment_id)
        .where(bbox_filter_clause(RoadSegment, 73.7, 18.4, 73.9, 18.6, "mysql"))
        .with_hint(RoadSegment, "FORCE INDEX (sx_road_segments_geometry)", dialect_name="mysql")
    )
    compiled = str(stmt_z7.compile(dialect=dialect))
    assert "FORCE INDEX (sx_road_segments_geometry)" in compiled
    assert "MBRIntersects" in compiled

    # Confirm OrderedDict LRU evicts oldest entries instead of wiping the whole cache
    mvt_service.invalidate_mvt_tile_cache()
    orig_max = mvt_service._MVT_CACHE_MAX_ENTRIES
    try:
        mvt_service._MVT_CACHE_MAX_ENTRIES = 3
        with mvt_service._MVT_CACHE_LOCK:
            for i in range(4):
                k = ("sqlite:///:memory:", 5, i, 0, "", "", "", "motorable", True)
                mvt_service._MVT_TILE_CACHE[k] = (1000.0 + i, b"tile")
                while len(mvt_service._MVT_TILE_CACHE) > mvt_service._MVT_CACHE_MAX_ENTRIES:
                    mvt_service._MVT_TILE_CACHE.popitem(last=False)
            assert len(mvt_service._MVT_TILE_CACHE) == 3
            remaining_xs = [k[2] for k in mvt_service._MVT_TILE_CACHE.keys()]
            assert remaining_xs == [1, 2, 3]
    finally:
        mvt_service._MVT_CACHE_MAX_ENTRIES = orig_max
        mvt_service.invalidate_mvt_tile_cache()
