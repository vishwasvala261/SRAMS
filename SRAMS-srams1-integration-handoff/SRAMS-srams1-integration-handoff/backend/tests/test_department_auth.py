"""End-to-end tests for genuine Department/Administrator login, token verification, and server-side GIS jurisdiction scoping."""

import json
import uuid

from app.models.gis import AdminRegion, RoadSegment
from tests.conftest import make_payload


def test_department_login_me_and_server_jurisdiction_enforced_search(client, database):
    # 1. Attempting login before registration or with wrong credentials returns 401 cleanly
    bad_empty = client.post(
        "/api/departments/login",
        json={
            "department_id": "MHPN071201",
            "administration_id": "ADM-UNKNOWN1",
            "password": "Wrong!Password9",
        },
    )
    assert bad_empty.status_code == 401
    assert client.get("/api/departments/me").status_code == 401

    # 2. Seed Pune + Surat regions & NH 48 / MG Road segments across two cities
    mh_id, guj_id = str(uuid.uuid4()), str(uuid.uuid4())
    pune_dist, surat_dist = str(uuid.uuid4()), str(uuid.uuid4())
    pmc_id, smc_id = str(uuid.uuid4()), str(uuid.uuid4())
    wkt = "POLYGON((73.8 18.4, 73.9 18.4, 73.9 18.6, 73.8 18.6, 73.8 18.4))"

    with database.session() as s:
        with s.begin():
            s.add_all(
                [
                    AdminRegion(
                        region_id=mh_id,
                        name="Maharashtra",
                        name_key="maharashtra",
                        region_type="state",
                        admin_level=4,
                        lgd_code="27",
                        lgd_match_status="verified",
                        geometry=wkt,
                        min_lon=72.6,
                        min_lat=15.6,
                        max_lon=80.9,
                        max_lat=22.1,
                        verification_status="verified",
                    ),
                    AdminRegion(
                        region_id=guj_id,
                        name="Gujarat",
                        name_key="gujarat",
                        region_type="state",
                        admin_level=4,
                        lgd_code="24",
                        lgd_match_status="verified",
                        geometry=wkt,
                        min_lon=68.1,
                        min_lat=20.1,
                        max_lon=74.4,
                        max_lat=24.7,
                        verification_status="verified",
                    ),
                    AdminRegion(
                        region_id=pune_dist,
                        name="Pune District",
                        name_key="pune",
                        region_type="district",
                        admin_level=5,
                        parent_region_id=mh_id,
                        lgd_code="490",
                        lgd_match_status="verified",
                        geometry=wkt,
                        min_lon=73.4,
                        min_lat=18.0,
                        max_lon=74.9,
                        max_lat=19.2,
                        verification_status="verified",
                    ),
                    AdminRegion(
                        region_id=surat_dist,
                        name="Surat District",
                        name_key="surat",
                        region_type="district",
                        admin_level=5,
                        parent_region_id=guj_id,
                        lgd_code="459",
                        lgd_match_status="verified",
                        geometry=wkt,
                        min_lon=72.6,
                        min_lat=21.0,
                        max_lon=73.1,
                        max_lat=21.4,
                        verification_status="verified",
                    ),
                    AdminRegion(
                        region_id=pmc_id,
                        name="Pune Municipal Corporation",
                        name_key="punemunicipalcorporation",
                        region_type="municipality",
                        admin_level=8,
                        parent_region_id=pune_dist,
                        geometry=wkt,
                        min_lon=73.7,
                        min_lat=18.4,
                        max_lon=74.0,
                        max_lat=18.6,
                        verification_status="verified",
                        activation_status="active",
                    ),
                    AdminRegion(
                        region_id=smc_id,
                        name="Surat Municipal Corporation",
                        name_key="suratmunicipalcorporation",
                        region_type="municipality",
                        admin_level=8,
                        parent_region_id=surat_dist,
                        geometry=wkt,
                        min_lon=72.7,
                        min_lat=21.1,
                        max_lon=72.9,
                        max_lat=21.3,
                        verification_status="verified",
                        activation_status="active",
                    ),
                    RoadSegment(
                        segment_id=str(uuid.uuid4()),
                        segment_key="pune-mg-1",
                        road_name="MG Road Pune",
                        osm_way_ids=json.dumps([10001]),
                        primary_osm_way_id=10001,
                        highway="primary",
                        network_layer="motorable",
                        geometry="LINESTRING(73.84 18.51, 73.85 18.52)",
                        min_lon=73.84,
                        min_lat=18.51,
                        max_lon=73.85,
                        max_lat=18.52,
                        segment_length_m=100.0,
                        state_region_id=mh_id,
                        district_region_id=pune_dist,
                        municipality_region_id=pmc_id,
                        active=True,
                    ),
                    RoadSegment(
                        segment_id=str(uuid.uuid4()),
                        segment_key="surat-mg-1",
                        road_name="MG Road Surat",
                        osm_way_ids=json.dumps([20001]),
                        primary_osm_way_id=20001,
                        highway="primary",
                        network_layer="motorable",
                        geometry="LINESTRING(72.83 21.17, 72.84 21.18)",
                        min_lon=72.83,
                        min_lat=21.17,
                        max_lon=72.84,
                        max_lat=21.18,
                        segment_length_m=100.0,
                        state_region_id=guj_id,
                        district_region_id=surat_dist,
                        municipality_region_id=smc_id,
                        active=True,
                    ),
                ]
            )

    # 3. Register a genuine Pune Municipal Corporation department and log in with Admin #1
    reg = client.post("/api/departments/register", json=make_payload())
    assert reg.status_code == 201
    reg_data = reg.get_json()
    dept_id = reg_data["department"]["department_id"]
    admin_id = reg_data["administrators"][0]["administration_id"]

    # Wrong password fails with 401
    wrong_pw = client.post(
        "/api/departments/login",
        json={
            "department_id": dept_id,
            "administration_id": admin_id,
            "password": "Wrong!Password9",
        },
    )
    assert wrong_pw.status_code == 401

    # Valid credentials succeed with signed Bearer token + mapped Pune jurisdiction
    ok_login = client.post(
        "/api/departments/login",
        json={
            "department_id": dept_id,
            "administration_id": admin_id,
            "password": make_payload()["password"],
        },
    )
    assert ok_login.status_code == 200
    login_data = ok_login.get_json()
    token = login_data["token"]
    assert login_data["principal"]["governing_body_name"] == "Pune Municipal Corporation"
    assert pmc_id in login_data["principal"]["authorized_region_ids"]

    me = client.get("/api/departments/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.get_json()["principal"]["administration_id"] == admin_id

    # 4. Unauthenticated civilian search without region filter sees both Pune and Surat MG Roads
    pub_search = client.get("/api/v1/road-segments/search?q=MG%20Road")
    assert pub_search.status_code == 200
    pub_data = pub_search.get_json()["data"]
    assert pub_data["search_mode"] == "civilian_location_aware"
    assert pub_data["total_groups"] == 2

    # 5. Authenticated Pune admin search enforces server-side jurisdiction even if client supplies Surat ID!
    adm_search = client.get(
        f"/api/v1/road-segments/search?q=MG%20Road&state_id={guj_id}&region_id={smc_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert adm_search.status_code == 200
    adm_data = adm_search.get_json()["data"]
    assert adm_data["search_mode"] == "administrator_jurisdiction"
    assert adm_data["total_groups"] == 1
    assert adm_data["items"][0]["municipality_region_id"] == pmc_id

    # Malformed token rejected cleanly with 401
    bad_hdr = client.get(
        "/api/v1/road-segments/search?q=MG%20Road",
        headers={"Authorization": "Bearer invalid.token.here"},
    )
    assert bad_hdr.status_code == 401


def test_civil_engineer_provisioning_rbac_jurisdiction_and_token_revocation(client, database):
    mh_id, guj_id = str(uuid.uuid4()), str(uuid.uuid4())
    pune_dist, surat_dist = str(uuid.uuid4()), str(uuid.uuid4())
    pmc_id, smc_id = str(uuid.uuid4()), str(uuid.uuid4())
    pune_seg_id, surat_seg_id = str(uuid.uuid4()), str(uuid.uuid4())
    wkt = "POLYGON((73.8 18.4, 73.9 18.4, 73.9 18.6, 73.8 18.6, 73.8 18.4))"

    with database.session() as s:
        with s.begin():
            s.add_all(
                [
                    AdminRegion(region_id=mh_id, name="Maharashtra", name_key="maharashtra", region_type="state", admin_level=4, lgd_code="27", lgd_match_status="verified", geometry=wkt, min_lon=72.6, min_lat=15.6, max_lon=80.9, max_lat=22.1, verification_status="verified"),
                    AdminRegion(region_id=guj_id, name="Gujarat", name_key="gujarat", region_type="state", admin_level=4, lgd_code="24", lgd_match_status="verified", geometry=wkt, min_lon=68.1, min_lat=20.1, max_lon=74.4, max_lat=24.7, verification_status="verified"),
                    AdminRegion(region_id=pune_dist, name="Pune District", name_key="pune", region_type="district", admin_level=5, parent_region_id=mh_id, lgd_code="490", lgd_match_status="verified", geometry=wkt, min_lon=73.4, min_lat=18.0, max_lon=74.9, max_lat=19.2, verification_status="verified"),
                    AdminRegion(region_id=surat_dist, name="Surat District", name_key="surat", region_type="district", admin_level=5, parent_region_id=guj_id, lgd_code="459", lgd_match_status="verified", geometry=wkt, min_lon=72.6, min_lat=21.0, max_lon=73.1, max_lat=21.4, verification_status="verified"),
                    AdminRegion(region_id=pmc_id, name="Pune Municipal Corporation", name_key="punemunicipalcorporation", region_type="municipality", admin_level=8, parent_region_id=pune_dist, geometry=wkt, min_lon=73.7, min_lat=18.4, max_lon=74.0, max_lat=18.6, verification_status="verified", activation_status="active"),
                    AdminRegion(region_id=smc_id, name="Surat Municipal Corporation", name_key="suratmunicipalcorporation", region_type="municipality", admin_level=8, parent_region_id=surat_dist, geometry=wkt, min_lon=72.7, min_lat=21.1, max_lon=72.9, max_lat=21.3, verification_status="verified", activation_status="active"),
                    RoadSegment(segment_id=pune_seg_id, segment_key="pune-eng-1", road_name="FC Road", osm_way_ids=json.dumps([30001]), primary_osm_way_id=30001, highway="primary", network_layer="motorable", geometry="LINESTRING(73.84 18.51, 73.85 18.52)", min_lon=73.84, min_lat=18.51, max_lon=73.85, max_lat=18.52, segment_length_m=100.0, state_region_id=mh_id, district_region_id=pune_dist, municipality_region_id=pmc_id, active=True),
                    RoadSegment(segment_id=surat_seg_id, segment_key="surat-eng-1", road_name="Ring Road", osm_way_ids=json.dumps([40001]), primary_osm_way_id=40001, highway="primary", network_layer="motorable", geometry="LINESTRING(72.83 21.17, 72.84 21.18)", min_lon=72.83, min_lat=21.17, max_lon=72.84, max_lat=21.18, segment_length_m=100.0, state_region_id=guj_id, district_region_id=surat_dist, municipality_region_id=smc_id, active=True),
                ]
            )

    reg = client.post("/api/departments/register", json=make_payload()).get_json()
    dept_id = reg["department"]["department_id"]
    admin_id = reg["administrators"][0]["administration_id"]
    admin_token = client.post(
        "/api/departments/login",
        json={"department_id": dept_id, "administration_id": admin_id, "password": make_payload()["password"]},
    ).get_json()["token"]

    # 1. Civilians cannot access admin endpoints or mutate maintenance status
    assert client.post("/api/departments/engineers", json={"full_name": "X"}).status_code == 401
    assert client.get("/api/v1/gis/reports").status_code == 401
    assert client.post(f"/api/v1/road-segments/{pune_seg_id}/inspections", json={"condition": "red"}).status_code == 401
    assert client.patch(f"/api/v1/road-segments/{pune_seg_id}/maintenance", json={"work_status": "scheduled"}).status_code == 401

    # 2. Admin cannot assign out-of-jurisdiction regions to an engineer
    bad_assign = client.post(
        "/api/departments/engineers",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "full_name": "Sneha Patil",
            "email": "sneha.patil@pmc.example.in",
            "password": "Eng!Password9",
            "assigned_region_ids": [smc_id],
        },
    )
    assert bad_assign.status_code == 403

    # 3. Admin provisions a Civil Engineer cleanly
    eng_res = client.post(
        "/api/departments/engineers",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "full_name": "Sneha Patil",
            "email": "sneha.patil@pmc.example.in",
            "designation": "Senior Field Engineer",
            "password": "Eng!Password9",
        },
    )
    assert eng_res.status_code == 201
    eng_code = eng_res.get_json()["data"]["engineer_code"]
    assert eng_code.startswith("ENG-")

    # 4. Admin cannot forge Civil Engineer field condition inspection directly (RBAC separation)
    admin_inspect = client.post(
        f"/api/v1/road-segments/{pune_seg_id}/inspections",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"condition": "red", "inspection_notes": "Admin attempt"},
    )
    assert admin_inspect.status_code == 403

    # 5. Engineer signs in cleanly and submits verified field inspection in Pune
    eng_login = client.post(
        "/api/engineers/login",
        json={"engineer_code": eng_code, "password": "Eng!Password9"},
    )
    assert eng_login.status_code == 200
    eng_token = eng_login.get_json()["token"]
    assert eng_login.get_json()["principal"]["role_type"] == "civil_engineer"

    # Engineer cannot access admin-only engineer provisioning or Surat out-of-jurisdiction segments
    assert client.post(
        "/api/departments/engineers",
        headers={"Authorization": f"Bearer {eng_token}"},
        json={"full_name": "Unauth", "email": "u@x.in", "password": "Eng!Password9"},
    ).status_code == 403
    assert client.post(
        f"/api/v1/road-segments/{surat_seg_id}/inspections",
        headers={"Authorization": f"Bearer {eng_token}"},
        json={"condition": "red"},
    ).status_code == 403

    insp_ok = client.post(
        f"/api/v1/road-segments/{pune_seg_id}/inspections",
        headers={"Authorization": f"Bearer {eng_token}"},
        json={
            "condition": "red",
            "maintenance_priority": "critical",
            "work_status": "in_progress",
            "inspection_notes": "Deep pothole cluster observed near junction",
        },
    )
    assert insp_ok.status_code == 201
    assert insp_ok.get_json()["data"]["condition"] == "red"
    assert insp_ok.get_json()["data"]["maintenance_priority"] == "critical"

    # Priority filter works in search & tile filters after inspection
    prio_search = client.get("/api/v1/road-segments/search?q=FC&priority=critical")
    assert prio_search.status_code == 200 and prio_search.get_json()["data"]["total_groups"] == 1

    # Detail endpoint exposes maintenance_actions audit history
    detail = client.get(f"/api/v1/road-segments/{pune_seg_id}").get_json()["data"]
    assert len(detail["maintenance_actions"]) == 1
    assert detail["maintenance_actions"][0]["work_status"] == "in_progress"

    # Admin updates maintenance schedule status cleanly without altering condition
    sched = client.patch(
        f"/api/v1/road-segments/{pune_seg_id}/maintenance",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"work_status": "completed", "inspection_notes": "Resurfacing signed off"},
    )
    assert sched.status_code == 200
    assert sched.get_json()["data"]["condition"] == "red"
    assert sched.get_json()["data"]["action"]["work_status"] == "completed"

    # 6. Token revocation on /logout blocks replay immediately
    assert client.post("/api/departments/logout", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200
    assert client.get("/api/departments/me", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 401
    assert client.post("/api/engineers/logout", headers={"Authorization": f"Bearer {eng_token}"}).status_code == 200
    assert client.get("/api/engineers/me", headers={"Authorization": f"Bearer {eng_token}"}).status_code == 401
