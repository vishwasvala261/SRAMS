"""Tests for nationwide hierarchy overview, intelligence tier classification, and MVT activation styling props."""

import json
import math
import uuid

import mapbox_vector_tile

from app.models.gis import AdminRegion, RoadSegment


def _tile_xy(lon: float, lat: float, z: int):
    n = 1 << z
    x = int((lon + 180.0) / 360.0 * n)
    lat_rad = math.radians(lat)
    y = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return x, y


def test_national_overview_and_mvt_activation_tiers(client, database):
    india_id = str(uuid.uuid4())
    mh_id = str(uuid.uuid4())
    ka_id = str(uuid.uuid4())
    pune_dist_id = str(uuid.uuid4())
    blr_dist_id = str(uuid.uuid4())
    pmc_id = str(uuid.uuid4())
    bm_id = str(uuid.uuid4())

    mh_poly = "POLYGON((72.6 15.6, 80.9 15.6, 80.9 22.1, 72.6 22.1, 72.6 15.6))"
    pune_poly = "POLYGON((73.70 18.35, 74.05 18.35, 74.05 18.65, 73.70 18.65, 73.70 18.35))"
    ka_poly = "POLYGON((74.0 11.6, 78.6 11.6, 78.6 18.5, 74.0 18.5, 74.0 11.6))"
    blr_poly = "POLYGON((77.45 12.85, 77.75 12.85, 77.75 13.10, 77.45 13.10, 77.45 12.85))"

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
                        geometry=mh_poly,
                        min_lon=68.0,
                        min_lat=6.5,
                        max_lon=97.5,
                        max_lat=37.5,
                        verification_status="clipped_border_closed",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=mh_id,
                        name="Maharashtra",
                        name_key="maharashtra",
                        region_type="state",
                        admin_level=4,
                        parent_region_id=india_id,
                        lgd_code="27",
                        lgd_match_status="verified",
                        geometry=mh_poly,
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
                        lgd_code="29",
                        lgd_match_status="verified",
                        geometry=ka_poly,
                        min_lon=74.0,
                        min_lat=11.6,
                        max_lon=78.6,
                        max_lat=18.5,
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
                        lgd_code="490",
                        lgd_match_status="verified",
                        geometry=pune_poly,
                        min_lon=73.70,
                        min_lat=18.35,
                        max_lon=74.05,
                        max_lat=18.65,
                        verification_status="verified",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=blr_dist_id,
                        name="Bengaluru Urban",
                        name_key="bengaluruurban",
                        region_type="district",
                        admin_level=5,
                        parent_region_id=ka_id,
                        lgd_match_status="unmatched",
                        geometry=blr_poly,
                        min_lon=77.45,
                        min_lat=12.85,
                        max_lon=77.75,
                        max_lat=13.10,
                        verification_status="pending",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=pmc_id,
                        name="Activated City A",
                        name_key="activatedcitya",
                        region_type="municipality",
                        admin_level=8,
                        parent_region_id=pune_dist_id,
                        geometry=pune_poly,
                        min_lon=73.70,
                        min_lat=18.35,
                        max_lon=74.05,
                        max_lat=18.65,
                        verification_status="verified",
                        activation_status="active",
                    ),
                    AdminRegion(
                        region_id=bm_id,
                        name="Unactivated City B",
                        name_key="unactivatedcityb",
                        region_type="municipality",
                        admin_level=8,
                        parent_region_id=blr_dist_id,
                        geometry=blr_poly,
                        min_lon=77.45,
                        min_lat=12.85,
                        max_lon=77.75,
                        max_lat=13.10,
                        verification_status="pending",
                        activation_status="inactive",
                    ),
                    RoadSegment(
                        segment_id=str(uuid.uuid4()),
                        segment_key="city-a-1",
                        road_name="Station Road",
                        osm_way_ids=json.dumps([9001]),
                        primary_osm_way_id=9001,
                        highway="primary",
                        network_layer="motorable",
                        geometry="LINESTRING(73.84 18.51, 73.85 18.52)",
                        min_lon=73.84,
                        min_lat=18.51,
                        max_lon=73.85,
                        max_lat=18.52,
                        segment_length_m=1500.0,
                        country_region_id=india_id,
                        state_region_id=mh_id,
                        district_region_id=pune_dist_id,
                        municipality_region_id=pmc_id,
                        condition="grey",
                        assessment_status="unverified",
                        active=True,
                    ),
                ]
            )

    # 1. National overview separates geographic coverage vs SRAMS intelligence activation
    ov = client.get("/api/v1/gis/national-overview")
    assert ov.status_code == 200
    data = ov.get_json()["data"]
    assert data["hierarchy"]["states"] == 2
    assert data["hierarchy"]["municipalities"] == 2
    assert data["coverage"]["activated_municipalities_count"] == 1
    assert data["coverage"]["awaiting_activation_municipalities_count"] == 1
    assert data["coverage"]["intelligence_coverage_municipalities_pct"] == 50.0
    assert data["coverage"]["intelligence_coverage_states_pct"] == 50.0
    assert data["roads"]["total_imported_segments"] == 1

    by_name = {item["name"]: item for item in data["states_summary"]}
    assert by_name["Maharashtra"]["intelligence_tier"] == "partial"
    assert by_name["Maharashtra"]["has_active_roads"] is True
    assert by_name["Karnataka"]["intelligence_tier"] == "awaiting_activation"
    assert by_name["Karnataka"]["has_active_roads"] is False
    assert by_name["Karnataka"]["active_segment_count"] == 0

    # 2. `/api/v1/regions` exposes derived intelligence tiers honestly
    regs = {r["name"]: r for r in client.get("/api/v1/regions?limit=50").get_json()["data"]["items"]}
    assert regs["Activated City A"]["intelligence_tier"] == "active"
    assert regs["Maharashtra"]["intelligence_tier"] == "partial"
    assert regs["Karnataka"]["intelligence_tier"] == "awaiting_activation"
    assert regs["Unactivated City B"]["intelligence_tier"] == "context_only"

    # 3. MVT tiles emit activation_status & intelligence_tier at national & municipal zoom
    tx5, ty5 = _tile_xy(73.845, 18.515, 5)
    mvt5 = mapbox_vector_tile.decode(client.get(f"/api/v1/gis/tiles/5/{tx5}/{ty5}.mvt").data)
    props5 = {f["properties"]["name"]: f["properties"] for f in mvt5["admin_regions"]["features"]}
    assert props5["Maharashtra"]["intelligence_tier"] == "partial"
    assert props5["Maharashtra"]["has_active_roads"] is True

    tx11, ty11 = _tile_xy(73.845, 18.515, 11)
    mvt11 = mapbox_vector_tile.decode(client.get(f"/api/v1/gis/tiles/11/{tx11}/{ty11}.mvt").data)
    props11 = {f["properties"]["name"]: f["properties"] for f in mvt11["admin_regions"]["features"]}
    assert props11["Activated City A"]["intelligence_tier"] == "active"
    assert props11["Activated City A"]["activation_status"] == "active"

    bx11, by11 = _tile_xy(77.55, 12.95, 11)
    bmvt11 = mapbox_vector_tile.decode(client.get(f"/api/v1/gis/tiles/11/{bx11}/{by11}.mvt").data)
    bprops11 = {f["properties"]["name"]: f["properties"] for f in bmvt11["admin_regions"]["features"]}
    assert bprops11["Unactivated City B"]["intelligence_tier"] == "context_only"
    assert bprops11["Unactivated City B"]["has_active_roads"] is False
