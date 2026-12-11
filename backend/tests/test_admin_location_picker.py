from shapely.geometry import box
from sqlalchemy import select

from app.models.department import Department
from app.models.gis import AdminRegion
from app.routes import gis_routes


DEPARTMENT_ID = "DEPT-LOC-TEST"
AUTH_REGION_ID = "region-auth-test"
LOCALITY_ID = "region-locality-test"


def _seed_department_scope(database):
    authorized = box(73.80, 18.40, 73.90, 18.60)
    locality = box(73.83, 18.48, 73.87, 18.54)
    outside = box(73.95, 18.48, 74.00, 18.54)
    with database.session() as session, session.begin():
        session.add(Department(
            department_id=DEPARTMENT_ID,
            department_name="Test City Roads",
            department_name_key="testcityroads",
            department_head="Test Administrator",
            official_email="admin@example.test",
            contact_number="1234567890",
            state_code="27",
            state_name="Test State",
            district_id="123",
            district_name="Test District",
            governing_body_id="456",
            governing_body_name="Test City Municipal Corporation",
            governing_body_name_key="testcitymunicipalcorporation",
            governing_body_type="MUNICIPAL_CORPORATION",
            password_hash="test-hash",
        ))
        session.add_all([
            AdminRegion(
                region_id=AUTH_REGION_ID,
                name="Test City Municipal Corporation",
                name_key="testcity",
                region_type="municipality",
                lgd_code="456",
                geometry=authorized.wkt,
                min_lon=73.80,
                min_lat=18.40,
                max_lon=73.90,
                max_lat=18.60,
                verification_status="verified",
                activation_status="active",
            ),
            AdminRegion(
                region_id=LOCALITY_ID,
                name="Example Test Area",
                name_key="exampletestarea",
                region_type="locality",
                parent_region_id=AUTH_REGION_ID,
                geometry=locality.wkt,
                min_lon=73.83,
                min_lat=18.48,
                max_lon=73.87,
                max_lat=18.54,
                verification_status="verified",
                activation_status="inactive",
            ),
            AdminRegion(
                region_id="region-outside-test",
                name="Example Outside Area",
                name_key="exampleoutsidearea",
                region_type="locality",
                geometry=outside.wkt,
                min_lon=73.95,
                min_lat=18.48,
                max_lon=74.00,
                max_lat=18.54,
                verification_status="verified",
                activation_status="active",
            ),
        ])


def _staff_principal(**_kwargs):
    return {"role_type": "administration", "department_id": DEPARTMENT_ID}


def test_dynamic_place_search_is_scoped_and_returns_only_verified_db_geometry(
    client, database, monkeypatch
):
    _seed_department_scope(database)
    monkeypatch.setattr(
        gis_routes,
        "_resolve_staff_principal_from_request",
        lambda **_kwargs: {
            "role_type": "administration",
            "department_id": DEPARTMENT_ID,
            "gis_scope": {"authorized_region_ids": [AUTH_REGION_ID]},
        },
    )

    response = client.get("/api/v1/inspection-locations/search?q=Example")

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert [item["name"] for item in data["items"]] == ["Example Test Area"]
    assert data["items"][0]["boundary_status"] == "verified"
    assert data["items"][0]["boundary_geometry"]["type"] == "Polygon"
    assert data["search_source"] == "srams_admin_regions"


def test_exact_pin_validation_uses_scope_and_rejects_forged_region(client, database, monkeypatch):
    _seed_department_scope(database)
    monkeypatch.setattr(
        gis_routes,
        "_resolve_staff_principal_from_request",
        lambda **_kwargs: {
            "role_type": "administration",
            "department_id": DEPARTMENT_ID,
            "gis_scope": {"authorized_region_ids": [AUTH_REGION_ID]},
        },
    )

    valid = client.post("/api/v1/inspection-locations/validate", json={
        "latitude": 18.51,
        "longitude": 73.85,
        "admin_region_id": LOCALITY_ID,
    })
    assert valid.status_code == 200
    assert valid.get_json()["data"]["valid"] is True
    assert valid.get_json()["data"]["admin_region_id"] == LOCALITY_ID

    forged = client.post("/api/v1/inspection-locations/validate", json={
        "latitude": 18.51,
        "longitude": 73.85,
        "admin_region_id": "region-outside-test",
    })
    assert forged.status_code == 400
    assert forged.get_json()["error"]["code"] == "LOCATION_NOT_AUTHORIZED"


def test_external_place_results_are_filtered_by_exact_authorized_geometry(
    database, monkeypatch
):
    from app.gis import place_search_service

    _seed_department_scope(database)
    monkeypatch.setattr(
        place_search_service,
        "_fetch_nominatim",
        lambda *_args: [
            {"lat": "18.51", "lon": "73.85", "name": "Inside result", "osm_type": "relation", "osm_id": 1,
             "geojson": box(73.84, 18.50, 73.86, 18.52).__geo_interface__},
            {"lat": "18.51", "lon": "73.97", "name": "Outside result", "osm_type": "node", "osm_id": 2},
        ],
    )
    with database.session() as session:
        department = session.execute(
            select(Department).where(Department.department_id == DEPARTMENT_ID)
        ).scalar_one()
        result = place_search_service.search_authorized_places(
            session, department, "Unstored place", provider_url="https://example.test/search"
        )

    assert [item["name"] for item in result["items"]] == ["Inside result"]
    assert result["items"][0]["region_id"] is None
    assert result["items"][0]["boundary_status"] == "provider_unverified"


def test_nearest_road_segment_prefers_in_scope_over_closer_out_of_scope_and_enforces_35m_and_ambiguity(
    client, database, monkeypatch
):
    from app.models.gis import RoadCorridor, RoadSegment

    _seed_department_scope(database)
    monkeypatch.setattr(
        gis_routes,
        "_resolve_staff_principal_from_request",
        lambda **_kwargs: {
            "role_type": "administration",
            "department_id": DEPARTMENT_ID,
            "gis_scope": {"authorized_region_ids": [AUTH_REGION_ID]},
        },
    )

    # Pin at (18.5000, 73.8500):
    # - Out-of-scope segment is 5m north (~18.500045)
    # - Valid in-scope segment is 15m south (~18.499865) linked to parent RoadCorridor
    with database.session() as session, session.begin():
        session.add_all([
            RoadCorridor(
                road_id="road-corridor-outside",
                road_code="SRAMS-OSM-9001",
                road_name="Outside Closer Road",
                region_id="region-outside-test",
                municipality_region_id="region-outside-test",
                source_system="osm",
                external_road_id="9001",
                road_type="primary",
                active=True,
            ),
            RoadCorridor(
                road_id="road-corridor-valid",
                road_code="SRAMS-OSM-9002",
                road_name="Authorized Road",
                region_id=AUTH_REGION_ID,
                municipality_region_id=AUTH_REGION_ID,
                source_system="osm",
                external_road_id="9002",
                road_type="primary",
                active=True,
            ),
            RoadSegment(
                segment_id="seg-out-of-scope-closer",
                road_id="road-corridor-outside",
                segment_key="seg-out-of-scope-closer",
                osm_way_ids="[]",
                primary_osm_way_id=1001,
                road_name="Outside Closer Road",
                highway="primary",
                network_layer="motorable",
                geometry="LINESTRING(73.8495 18.500045, 73.8505 18.500045)",
                min_lon=73.8495,
                min_lat=18.500045,
                max_lon=73.8505,
                max_lat=18.500045,
                segment_length_m=100.0,
                municipality_region_id="region-outside-test",
                active=True,
            ),
            RoadSegment(
                segment_id="seg-in-scope-valid",
                road_id="road-corridor-valid",
                segment_key="seg-in-scope-valid",
                osm_way_ids="[]",
                primary_osm_way_id=1001,
                road_name="Authorized Road",
                highway="primary",
                network_layer="motorable",
                geometry="LINESTRING(73.8495 18.499865, 73.8505 18.499865)",
                min_lon=73.8495,
                min_lat=18.499865,
                max_lon=73.8505,
                max_lat=18.499865,
                segment_length_m=100.0,
                municipality_region_id=AUTH_REGION_ID,
                active=True,
            ),
            RoadSegment(
                segment_id="seg-missing-parent-road",
                road_id=None,
                segment_key="seg-missing-parent-road",
                osm_way_ids="[]",
                primary_osm_way_id=1005,
                road_name="Orphan Segment",
                highway="residential",
                network_layer="motorable",
                geometry="LINESTRING(73.8695 18.5200, 73.8705 18.5200)",
                min_lon=73.8695,
                min_lat=18.5200,
                max_lon=73.8705,
                max_lat=18.5200,
                segment_length_m=100.0,
                municipality_region_id=AUTH_REGION_ID,
                active=True,
            ),
        ])

    resp = client.get("/api/v1/road-segments/nearest?lat=18.5000&lon=73.8500")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["matched"] is True
    assert data["segment_id"] == "seg-in-scope-valid"
    assert data["segment"]["properties"]["segment_id"] == "seg-in-scope-valid"
    assert data["road_id"] == "road-corridor-valid"
    assert data["road_type"] == "primary"
    assert data["distance_m"] <= 35.0

    # Segment with NULL parent road_id reports integrity issue rather than faking a parent ID
    orphan_resp = client.get("/api/v1/road-segments/nearest?lat=18.5200&lon=73.8700")
    assert orphan_resp.status_code == 200
    orphan_data = orphan_resp.get_json()["data"]
    assert orphan_data["matched"] is False
    assert orphan_data["status"] == "unmatched_missing_parent_road"
    assert orphan_data["road_id"] is None
    assert orphan_data["segment"] is None

    # Farther than 35m -> no match
    far_resp = client.get("/api/v1/road-segments/nearest?lat=18.5010&lon=73.8500")
    assert far_resp.status_code == 200
    far_data = far_resp.get_json()["data"]
    assert far_data["matched"] is False
    assert far_data["segment"] is None

    # Ambiguous equidistant in-scope segments (>5m away, <1.5m diff)
    with database.session() as session, session.begin():
        session.add_all([
            RoadSegment(
                segment_id="seg-ambig-a",
                segment_key="seg-ambig-a",
                osm_way_ids="[]",
                primary_osm_way_id=1001,
                road_name="Ambiguous Road A",
                highway="primary",
                network_layer="motorable",
                geometry="LINESTRING(73.8595 18.5101, 73.8605 18.5101)",
                min_lon=73.8595,
                min_lat=18.5101,
                max_lon=73.8605,
                max_lat=18.5101,
                segment_length_m=100.0,
                municipality_region_id=AUTH_REGION_ID,
                active=True,
            ),
            RoadSegment(
                segment_id="seg-ambig-b",
                segment_key="seg-ambig-b",
                osm_way_ids="[]",
                primary_osm_way_id=1001,
                road_name="Ambiguous Road B",
                highway="primary",
                network_layer="motorable",
                geometry="LINESTRING(73.8595 18.5099, 73.8605 18.5099)",
                min_lon=73.8595,
                min_lat=18.5099,
                max_lon=73.8605,
                max_lat=18.5099,
                segment_length_m=100.0,
                municipality_region_id=AUTH_REGION_ID,
                active=True,
            ),
        ])

    ambig_resp = client.get("/api/v1/road-segments/nearest?lat=18.5100&lon=73.8600")
    assert ambig_resp.status_code == 200
    ambig_data = ambig_resp.get_json()["data"]
    assert ambig_data["matched"] is False
    assert ambig_data["status"] == "unmatched_ambiguous"
    assert ambig_data["segment"] is None


def test_coordinate_validation_and_nearest_road_match_support_civil_engineer_and_preserve_exact_coords(
    client, database, monkeypatch
):
    from app.models.gis import RoadCorridor, RoadSegment

    _seed_department_scope(database)
    with database.session() as session, session.begin():
        session.add(
            RoadCorridor(
                road_id="road-eng-coord-1",
                road_code="SRAMS-OSM-7701",
                road_name="Coordinate Test Road",
                region_id=AUTH_REGION_ID,
                municipality_region_id=AUTH_REGION_ID,
                source_system="osm",
                external_road_id="7701",
                road_type="secondary",
                active=True,
            )
        )
        session.flush()
        session.add(
            RoadSegment(
                segment_id="seg-eng-coord-1",
                road_id="road-eng-coord-1",
                segment_key="seg-eng-coord-1",
                osm_way_ids="[]",
                primary_osm_way_id=7701,
                road_name="Coordinate Test Road",
                highway="secondary",
                network_layer="motorable",
                geometry="LINESTRING(73.8495 18.5200, 73.8505 18.5200)",
                min_lon=73.8495,
                min_lat=18.5200,
                max_lon=73.8505,
                max_lat=18.5200,
                segment_length_m=100.0,
                municipality_region_id=AUTH_REGION_ID,
                active=True,
            )
        )

    monkeypatch.setattr(
        gis_routes,
        "_resolve_staff_principal_from_request",
        lambda **_kwargs: {
            "role_type": "civil_engineer",
            "department_id": DEPARTMENT_ID,
            "engineer_id": "ENG-COORD-1",
            "gis_scope": {"authorized_region_ids": [AUTH_REGION_ID]},
        },
    )

    # Exact searched coordinates within 35 m of road segment (18.5201, 73.8500)
    val_resp = client.post(
        "/api/v1/inspection-locations/validate",
        json={"latitude": 18.5201, "longitude": 73.8500},
    )
    assert val_resp.status_code == 200
    val_data = val_resp.get_json()["data"]
    assert val_data["valid"] is True
    assert val_data["latitude"] == 18.5201
    assert val_data["longitude"] == 73.8500

    nearest_resp = client.get("/api/v1/road-segments/nearest?lat=18.5201&lon=73.8500")
    assert nearest_resp.status_code == 200
    nearest = nearest_resp.get_json()["data"]
    assert nearest["matched"] is True
    assert nearest["road_id"] == "road-eng-coord-1"
    assert nearest["segment_id"] == "seg-eng-coord-1"
    assert nearest["road_name"] == "Coordinate Test Road"
    assert nearest["road_type"] == "secondary"
    # Entered coordinates are preserved, not overwritten with segment endpoints/midpoint
    assert nearest["latitude"] == 18.5201
    assert nearest["longitude"] == 73.8500

    # Coordinates outside authorized jurisdiction are rejected
    outside_val = client.post(
        "/api/v1/inspection-locations/validate",
        json={"latitude": 18.5201, "longitude": 73.9800},
    )
    assert outside_val.status_code == 400
    assert outside_val.get_json()["error"]["code"] == "LOCATION_NOT_AUTHORIZED"
