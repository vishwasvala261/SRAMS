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
    monkeypatch.setattr(gis_routes, "_resolve_staff_principal_from_request", _staff_principal)

    response = client.get("/api/v1/inspection-locations/search?q=Example")

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert [item["name"] for item in data["items"]] == ["Example Test Area"]
    assert data["items"][0]["boundary_status"] == "verified"
    assert data["items"][0]["boundary_geometry"]["type"] == "Polygon"
    assert data["search_source"] == "srams_admin_regions"


def test_exact_pin_validation_uses_scope_and_rejects_forged_region(client, database, monkeypatch):
    _seed_department_scope(database)
    monkeypatch.setattr(gis_routes, "_resolve_staff_principal_from_request", _staff_principal)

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
