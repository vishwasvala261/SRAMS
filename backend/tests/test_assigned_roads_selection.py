"""Tests for Existing Assigned Road Selection (`GET /api/v1/assignments/assigned-roads`) and Assignment Integrity."""

from datetime import timedelta

from sqlalchemy import select

from app.models import (
    ASSIGNMENT_STATUS_COMPLETED,
    ASSIGNMENT_STATUS_PENDING,
    InspectionAssignment,
)
from app.models.gis import AdminRegion, RoadCorridor, RoadSegment, RoadSegmentSource
from .test_assignment_integration_api import _complete_report_payload, _make_img, _setup_departments_and_users


def _seed_gis_roads_for_pune_and_surat(database):
    pune_wkt = "POLYGON((73.7 18.4, 74.0 18.4, 74.0 18.6, 73.7 18.6, 73.7 18.4))"
    surat_wkt = "POLYGON((72.7 21.1, 72.9 21.1, 72.9 21.3, 72.7 21.3, 72.7 21.1))"

    with database.session() as session, session.begin():
        session.add_all(
            [
                AdminRegion(
                    region_id="reg-pmc-assigned",
                    name="Pune Municipal Corporation",
                    name_key="punemunicipalcorporation",
                    region_type="municipality",
                    lgd_code="251530",
                    geometry=pune_wkt,
                    min_lon=73.7,
                    min_lat=18.4,
                    max_lon=74.0,
                    max_lat=18.6,
                    verification_status="verified",
                    activation_status="active",
                ),
                AdminRegion(
                    region_id="reg-smc-assigned",
                    name="Surat Municipal Corporation",
                    name_key="suratmunicipalcorporation",
                    region_type="municipality",
                    lgd_code="300459",
                    geometry=surat_wkt,
                    min_lon=72.7,
                    min_lat=21.1,
                    max_lon=72.9,
                    max_lat=21.3,
                    verification_status="verified",
                    activation_status="active",
                ),
                RoadCorridor(
                    road_id="road-pmc-fc",
                    road_code="SRAMS-OSM-5001",
                    road_name="Fergusson College Road",
                    region_id="reg-pmc-assigned",
                    municipality_region_id="reg-pmc-assigned",
                    source_system="osm",
                    external_road_id="5001",
                    road_type="primary",
                    active=True,
                ),
                RoadCorridor(
                    road_id="road-pmc-jm",
                    road_code="SRAMS-OSM-5002",
                    road_name="Jangli Maharaj Road",
                    region_id="reg-pmc-assigned",
                    municipality_region_id="reg-pmc-assigned",
                    source_system="osm",
                    external_road_id="5002",
                    road_type="secondary",
                    active=True,
                ),
                RoadCorridor(
                    road_id="road-pmc-unassigned",
                    road_code="SRAMS-OSM-5003",
                    road_name="Never Assigned Road",
                    region_id="reg-pmc-assigned",
                    municipality_region_id="reg-pmc-assigned",
                    source_system="osm",
                    external_road_id="5003",
                    road_type="tertiary",
                    active=True,
                ),
                RoadCorridor(
                    road_id="road-pmc-inactive",
                    road_code="SRAMS-OSM-5004",
                    road_name="Inactive Corridor Road",
                    region_id="reg-pmc-assigned",
                    municipality_region_id="reg-pmc-assigned",
                    source_system="osm",
                    external_road_id="5004",
                    road_type="tertiary",
                    active=False,
                ),
                RoadCorridor(
                    road_id="road-smc-other",
                    road_code="SRAMS-OSM-6001",
                    road_name="Surat Ring Road",
                    region_id="reg-smc-assigned",
                    municipality_region_id="reg-smc-assigned",
                    source_system="osm",
                    external_road_id="6001",
                    road_type="primary",
                    active=True,
                ),
                RoadSegment(
                    segment_id="seg-fc-1",
                    road_id="road-pmc-fc",
                    segment_key="seg-fc-1",
                    osm_way_ids="[5001]",
                    primary_osm_way_id=5001,
                    road_name="Fergusson College Road",
                    highway="primary",
                    network_layer="motorable",
                    geometry="LINESTRING(73.840 18.520, 73.842 18.520)",
                    min_lon=73.840,
                    min_lat=18.520,
                    max_lon=73.842,
                    max_lat=18.520,
                    segment_length_m=210.0,
                    municipality_region_id="reg-pmc-assigned",
                    active=True,
                ),
                RoadSegment(
                    segment_id="seg-fc-2",
                    road_id="road-pmc-fc",
                    segment_key="seg-fc-2",
                    osm_way_ids="[5001]",
                    primary_osm_way_id=5001,
                    road_name="Fergusson College Road",
                    highway="primary",
                    network_layer="motorable",
                    geometry="LINESTRING(73.842 18.520, 73.844 18.520)",
                    min_lon=73.842,
                    min_lat=18.520,
                    max_lon=73.844,
                    max_lat=18.520,
                    segment_length_m=210.0,
                    municipality_region_id="reg-pmc-assigned",
                    active=True,
                ),
                RoadSegment(
                    segment_id="seg-jm-1",
                    road_id="road-pmc-jm",
                    segment_key="seg-jm-1",
                    osm_way_ids="[5002]",
                    primary_osm_way_id=5002,
                    road_name="Jangli Maharaj Road",
                    highway="secondary",
                    network_layer="motorable",
                    geometry="LINESTRING(73.845 18.522, 73.847 18.522)",
                    min_lon=73.845,
                    min_lat=18.522,
                    max_lon=73.847,
                    max_lat=18.522,
                    segment_length_m=180.0,
                    municipality_region_id="reg-pmc-assigned",
                    active=True,
                ),
                RoadSegment(
                    segment_id="seg-unassigned-1",
                    road_id="road-pmc-unassigned",
                    segment_key="seg-unassigned-1",
                    osm_way_ids="[5003]",
                    primary_osm_way_id=5003,
                    road_name="Never Assigned Road",
                    highway="tertiary",
                    network_layer="motorable",
                    geometry="LINESTRING(73.850 18.525, 73.852 18.525)",
                    min_lon=73.850,
                    min_lat=18.525,
                    max_lon=73.852,
                    max_lat=18.525,
                    segment_length_m=150.0,
                    municipality_region_id="reg-pmc-assigned",
                    active=True,
                ),
                RoadSegment(
                    segment_id="seg-inactive-1",
                    road_id="road-pmc-inactive",
                    segment_key="seg-inactive-1",
                    osm_way_ids="[5004]",
                    primary_osm_way_id=5004,
                    road_name="Inactive Corridor Road",
                    highway="tertiary",
                    network_layer="motorable",
                    geometry="LINESTRING(73.855 18.526, 73.857 18.526)",
                    min_lon=73.855,
                    min_lat=18.526,
                    max_lon=73.857,
                    max_lat=18.526,
                    segment_length_m=120.0,
                    municipality_region_id="reg-pmc-assigned",
                    active=True,
                ),
                RoadSegment(
                    segment_id="seg-smc-1",
                    road_id="road-smc-other",
                    segment_key="seg-smc-1",
                    osm_way_ids="[6001]",
                    primary_osm_way_id=6001,
                    road_name="Surat Ring Road",
                    highway="primary",
                    network_layer="motorable",
                    geometry="LINESTRING(72.800 21.170, 72.802 21.170)",
                    min_lon=72.800,
                    min_lat=21.170,
                    max_lon=72.802,
                    max_lat=21.170,
                    segment_length_m=200.0,
                    municipality_region_id="reg-smc-assigned",
                    active=True,
                ),
            ]
        )
        session.flush()
        session.add(
            RoadSegmentSource(
                source_id="src-fc-1",
                segment_id="seg-fc-1",
                source_type="osm_way",
                osm_way_id=5001,
                raw_tags_json='{"name": "Fergusson College Road", "highway": "primary"}',
            )
        )


def _complete_assignment_via_engineer(c_eng, eng_csrf, asgn):
    start_res = c_eng.post(
        f"/api/engineer/inspections/assignments/{asgn['assignment_id']}/start",
        headers={"X-CSRF-Token": eng_csrf},
    )
    assert start_res.status_code == 200
    payload = _complete_report_payload(
        assignment_id=asgn["assignment_id"],
        road_id=asgn["road_id"],
        road_name=asgn["road_name"],
        road_location=asgn["location"],
        road_segment_id=asgn["road_segment_id"],
        latitude=asgn["latitude"],
        longitude=asgn["longitude"],
        location_match_status="matched",
        location_source=asgn["location_source"],
    )
    draft_res = c_eng.post(
        "/api/engineer/inspections/draft",
        json={"assignment_id": asgn["assignment_id"], **payload},
        headers={"X-CSRF-Token": eng_csrf},
    )
    assert draft_res.status_code == 200, draft_res.get_json()
    insp_id = draft_res.get_json()["inspection"]["inspection_id"]
    for idx in range(5):
        photo_res = c_eng.post(
            f"/api/engineer/inspections/{insp_id}/photos",
            data={"photographs": (_make_img(), f"road{idx}.jpg")},
            content_type="multipart/form-data",
            headers={"X-CSRF-Token": eng_csrf},
        )
        assert photo_res.status_code in (200, 201), photo_res.get_json()
    submit_res = c_eng.post(
        f"/api/engineer/inspections/{insp_id}/submit",
        json=payload,
        headers={"X-CSRF-Token": eng_csrf},
    )
    assert submit_res.status_code == 200, submit_res.get_json()


def test_assigned_roads_endpoint_dedupes_scopes_and_supports_search_and_multi_segment(app, clock, database):
    env = _setup_departments_and_users(app)
    _seed_gis_roads_for_pune_and_surat(database)

    c_a1, _, csrf_a1 = env["admin_a1"]
    c_b, _, csrf_b = env["admin_b"]
    c_eng_a1, eng_a1_id, eng_a1_csrf = env["eng_a1"]

    # Unauthenticated and engineer-only callers are rejected
    assert app.test_client().get("/api/v1/assignments/assigned-roads").status_code == 401
    assert c_eng_a1.get("/api/v1/assignments/assigned-roads").status_code == 401

    deadline = (clock.moment + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")

    # 1. Create & complete assignment #1 on Fergusson College Road (seg-fc-1) via map_pin
    res1 = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "road-pmc-fc",
            "road_name": "Fergusson College Road",
            "location": "Pune Municipal Corporation · 18.520000, 73.841000",
            "assigned_engineer_id": eng_a1_id,
            "deadline": deadline,
            "road_segment_id": "seg-fc-1",
            "latitude": 18.5200,
            "longitude": 73.8410,
            "location_match_status": "matched",
            "location_source": "map_pin",
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert res1.status_code == 201, res1.get_json()
    _complete_assignment_via_engineer(c_eng_a1, eng_a1_csrf, res1.get_json()["assignment"])

    # 2. Create & complete assignment #2 on the SAME parent road (seg-fc-2)
    clock.moment = clock.moment + timedelta(minutes=5)
    res2 = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "road-pmc-fc",
            "road_name": "Fergusson College Road",
            "location": "Pune Municipal Corporation · 18.520000, 73.843000",
            "assigned_engineer_id": eng_a1_id,
            "deadline": (clock.moment + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
            "road_segment_id": "seg-fc-2",
            "latitude": 18.5200,
            "longitude": 73.8430,
            "location_match_status": "matched",
            "location_source": "map_pin",
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert res2.status_code == 201, res2.get_json()
    _complete_assignment_via_engineer(c_eng_a1, eng_a1_csrf, res2.get_json()["assignment"])

    # 3. Create assignment on Jangli Maharaj Road (Pending)
    res3 = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "road-pmc-jm",
            "road_name": "Jangli Maharaj Road",
            "location": "Pune Municipal Corporation · 18.522000, 73.846000",
            "assigned_engineer_id": eng_a1_id,
            "deadline": (clock.moment + timedelta(days=4)).strftime("%Y-%m-%dT%H:%M"),
            "road_segment_id": "seg-jm-1",
            "latitude": 18.5220,
            "longitude": 73.8460,
            "location_match_status": "matched",
            "location_source": "map_pin",
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert res3.status_code == 201, res3.get_json()

    # 4. Seed invalid/missing corridor relationships + other-department assignment (Surat)
    with database.session() as session, session.begin():
        session.add_all(
            [
                InspectionAssignment(
                    assignment_id="ASGN-LEGACY-ORPHAN",
                    department_id=env["dept_a"],
                    road_id="MISSING-CORRIDOR-ID",
                    normalized_road_id="MISSING-CORRIDOR-ID",
                    road_name="Legacy Road Without Corridor",
                    location="Pune Legacy",
                    assigned_engineer_id=eng_a1_id,
                    created_by_admin_id=env["admin_a1"][1],
                    deadline=(clock.moment + timedelta(days=5)).replace(tzinfo=None),
                    status=ASSIGNMENT_STATUS_COMPLETED,
                ),
                InspectionAssignment(
                    assignment_id="ASGN-INACTIVE-CORRIDOR",
                    department_id=env["dept_a"],
                    road_id="road-pmc-inactive",
                    normalized_road_id="ROAD-PMC-INACTIVE",
                    road_name="Inactive Corridor Road",
                    location="Pune Inactive",
                    road_segment_id="seg-inactive-1",
                    latitude=18.526,
                    longitude=73.856,
                    location_match_status="matched",
                    location_source="map_pin",
                    assigned_engineer_id=eng_a1_id,
                    created_by_admin_id=env["admin_a1"][1],
                    deadline=(clock.moment + timedelta(days=5)).replace(tzinfo=None),
                    status=ASSIGNMENT_STATUS_COMPLETED,
                ),
                InspectionAssignment(
                    assignment_id="ASGN-SURAT-OTHER",
                    department_id=env["dept_b"],
                    road_id="road-smc-other",
                    normalized_road_id="ROAD-SMC-OTHER",
                    road_name="Surat Ring Road",
                    location="Surat Municipal Corporation · 21.170000, 72.801000",
                    road_segment_id="seg-smc-1",
                    latitude=21.170,
                    longitude=72.801,
                    location_match_status="matched",
                    location_source="map_pin",
                    assigned_engineer_id=env["eng_b1_id"],
                    created_by_admin_id=env["admin_b"][1],
                    deadline=(clock.moment + timedelta(days=5)).replace(tzinfo=None),
                    status=ASSIGNMENT_STATUS_PENDING,
                ),
            ]
        )

    # Fetch assigned roads for Dept A
    resp = c_a1.get("/api/v1/assignments/assigned-roads")
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()["data"]
    items = data["items"]

    # Distinct valid roads only: no duplicates for road-pmc-fc, no unassigned road,
    # no missing corridor, no inactive corridor, no Surat road
    road_ids = [item["road_id"] for item in items]
    assert sorted(road_ids) == ["road-pmc-fc", "road-pmc-jm"]
    assert len(road_ids) == len(set(road_ids))

    fc_item = next(item for item in items if item["road_id"] == "road-pmc-fc")
    assert fc_item["road_code"] == "SRAMS-OSM-5001"
    assert fc_item["road_name"] == "Fergusson College Road"
    assert fc_item["road_type"] == "primary"
    assert fc_item["assignment_count"] == 2
    assert fc_item["has_active_assignment"] is False
    assert fc_item["segment_count"] == 2
    assert fc_item["default_segment_id"] == "seg-fc-2"
    assert fc_item["road_segment_id"] == "seg-fc-2"
    assert fc_item["latitude"] == 18.52
    assert fc_item["longitude"] == 73.843
    assert fc_item["location_source"] == "road_segment"
    assert [s["segment_id"] for s in fc_item["segments"]] == ["seg-fc-1", "seg-fc-2"]
    assert 5001 in fc_item["segments"][0]["osm_way_ids"]

    # Search by Road Name, Road Code, and Parent Road ID
    by_name = c_a1.get("/api/v1/assignments/assigned-roads?q=Jangli").get_json()["data"]["items"]
    assert [i["road_id"] for i in by_name] == ["road-pmc-jm"]

    by_id = c_a1.get("/api/v1/assignments/assigned-roads?q=road-pmc-fc").get_json()["data"]["items"]
    assert [i["road_id"] for i in by_id] == ["road-pmc-fc"]

    by_code = c_a1.get("/api/v1/assignments/assigned-roads?q=SRAMS-OSM-5001").get_json()["data"]["items"]
    assert [i["road_id"] for i in by_code] == ["road-pmc-fc"]

    # Dept B only sees Surat Ring Road
    b_items = c_b.get("/api/v1/assignments/assigned-roads").get_json()["data"]["items"]
    assert [i["road_id"] for i in b_items] == ["road-smc-other"]


def test_create_assignment_using_dropdown_selection_and_reject_invalid_relationships(app, clock, database):
    env = _setup_departments_and_users(app)
    _seed_gis_roads_for_pune_and_surat(database)

    c_a1, _, csrf_a1 = env["admin_a1"]
    c_eng_a1, eng_a1_id, eng_a1_csrf = env["eng_a1"]

    # Seed & complete initial assignment so Fergusson College Road appears in dropdown
    dl1 = (clock.moment + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    first = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "road-pmc-fc",
            "road_name": "Fergusson College Road",
            "location": "Pune Municipal Corporation · 18.520000, 73.841000",
            "assigned_engineer_id": eng_a1_id,
            "deadline": dl1,
            "road_segment_id": "seg-fc-1",
            "latitude": 18.5200,
            "longitude": 73.8410,
            "location_match_status": "matched",
            "location_source": "map_pin",
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert first.status_code == 201
    _complete_assignment_via_engineer(c_eng_a1, eng_a1_csrf, first.get_json()["assignment"])

    # Invalid / mismatched road_id vs segment_id must be rejected safely
    bad_mismatch = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "road-pmc-jm",
            "road_name": "Jangli Maharaj Road",
            "location": "Pune Municipal Corporation · 18.520000, 73.843000",
            "assigned_engineer_id": eng_a1_id,
            "deadline": (clock.moment + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
            "road_segment_id": "seg-fc-2",
            "latitude": 18.5200,
            "longitude": 73.8430,
            "location_match_status": "matched",
            "location_source": "road_segment",
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert bad_mismatch.status_code == 400
    assert "road_id" in bad_mismatch.get_json()["error"]["fields"]

    # Missing road_id & segment_id rejected
    missing_road = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "",
            "road_name": "Some Road",
            "location": "Pune",
            "assigned_engineer_id": eng_a1_id,
            "deadline": (clock.moment + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert missing_road.status_code == 400

    # Inactive corridor rejected
    inactive_res = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "road-pmc-inactive",
            "road_name": "Inactive Corridor Road",
            "location": "Pune · 18.526000, 73.856000",
            "assigned_engineer_id": eng_a1_id,
            "deadline": (clock.moment + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
            "road_segment_id": "seg-inactive-1",
            "latitude": 18.526,
            "longitude": 73.856,
            "location_match_status": "matched",
            "location_source": "road_segment",
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert inactive_res.status_code == 400

    # Fetch assigned roads and use dropdown values (selecting seg-fc-2 on the same parent road)
    roads = c_a1.get("/api/v1/assignments/assigned-roads").get_json()["data"]["items"]
    fc_road = next(r for r in roads if r["road_id"] == "road-pmc-fc")
    seg2 = next(s for s in fc_road["segments"] if s["segment_id"] == "seg-fc-2")

    create_from_dropdown = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": fc_road["road_id"],
            "road_name": seg2["road_name"],
            "location": seg2["location"],
            "road_segment_id": seg2["road_segment_id"],
            "latitude": seg2["latitude"],
            "longitude": seg2["longitude"],
            "location_match_status": "matched",
            "location_source": "road_segment",
            "admin_region_id": seg2["admin_region_id"],
            "admin_region_name": seg2["admin_region_name"],
            "match_distance_m": seg2["match_distance_m"],
            "assigned_engineer_id": eng_a1_id,
            "deadline": (clock.moment + timedelta(days=4)).strftime("%Y-%m-%dT%H:%M"),
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert create_from_dropdown.status_code == 201, create_from_dropdown.get_json()
    new_asgn = create_from_dropdown.get_json()["assignment"]
    assert new_asgn["road_id"] == "road-pmc-fc"
    assert new_asgn["road_segment_id"] == "seg-fc-2"
    assert new_asgn["location_source"] == "road_segment"
    assert new_asgn["location_match_status"] == "matched"
    assert new_asgn["status"] == ASSIGNMENT_STATUS_PENDING

    # Engineer workflow still works end-to-end on the dropdown-created assignment
    _complete_assignment_via_engineer(c_eng_a1, eng_a1_csrf, new_asgn)
    with database.session() as session:
        saved = session.execute(
            select(InspectionAssignment).where(
                InspectionAssignment.assignment_id == new_asgn["assignment_id"]
            )
        ).scalar_one()
        assert saved.status == ASSIGNMENT_STATUS_COMPLETED
        assert saved.road_id == "road-pmc-fc"
        assert saved.road_segment_id == "seg-fc-2"


def test_multiple_pending_assignments_allowed_for_same_parent_road(app, clock, database):
    env = _setup_departments_and_users(app)
    _seed_gis_roads_for_pune_and_surat(database)

    c_a1, _, csrf_a1 = env["admin_a1"]
    _, eng_a1_id, _ = env["eng_a1"]
    _, eng_a2_id, _ = env["eng_a2"]

    dl1 = (clock.moment + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    dl2 = (clock.moment + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")

    # 1. Schedule first Pending assignment on Fergusson College Road (seg-fc-1)
    first = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "road-pmc-fc",
            "road_name": "Fergusson College Road",
            "location": "Pune Municipal Corporation · 18.520000, 73.841000",
            "assigned_engineer_id": eng_a1_id,
            "deadline": dl1,
            "road_segment_id": "seg-fc-1",
            "latitude": 18.5200,
            "longitude": 73.8410,
            "location_match_status": "matched",
            "location_source": "map_pin",
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert first.status_code == 201, first.get_json()
    assert first.get_json()["assignment"]["status"] == ASSIGNMENT_STATUS_PENDING

    # 2. Road appears in assigned-roads dropdown immediately even while Pending
    roads = c_a1.get("/api/v1/assignments/assigned-roads").get_json()["data"]["items"]
    assert [r["road_id"] for r in roads] == ["road-pmc-fc"]
    fc_road = roads[0]
    assert fc_road["has_active_assignment"] is True

    # 3. Schedule a SECOND Pending assignment for the same Parent Road ID (both on seg-fc-2 and seg-fc-1)
    seg2 = next(s for s in fc_road["segments"] if s["segment_id"] == "seg-fc-2")
    second = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": fc_road["road_id"],
            "road_name": seg2["road_name"],
            "location": seg2["location"],
            "road_segment_id": seg2["road_segment_id"],
            "latitude": seg2["latitude"],
            "longitude": seg2["longitude"],
            "location_match_status": "matched",
            "location_source": "road_segment",
            "assigned_engineer_id": eng_a2_id,
            "deadline": dl2,
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert second.status_code == 201, second.get_json()
    assert second.get_json()["assignment"]["status"] == ASSIGNMENT_STATUS_PENDING
    assert second.get_json()["assignment"]["road_id"] == "road-pmc-fc"
    assert second.get_json()["assignment"]["road_segment_id"] == "seg-fc-2"

    # 4. Dropdown still returns exactly one deduplicated entry with assignment_count == 2
    roads_after = c_a1.get("/api/v1/assignments/assigned-roads").get_json()["data"]["items"]
    assert len(roads_after) == 1
    assert roads_after[0]["road_id"] == "road-pmc-fc"
    assert roads_after[0]["assignment_count"] == 2

