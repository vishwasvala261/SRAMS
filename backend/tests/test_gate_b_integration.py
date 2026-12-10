"""Gate B integration tests for dual-transport GIS auth (cookie+CSRF & Bearer) and internal GIS road lookup."""

import uuid

from app.models.gis import AdminRegion, RoadSegment, RoadWayMetadata
from tests.conftest import make_payload


def _seed_two_regions_and_roads(database):
    mh_id, guj_id = str(uuid.uuid4()), str(uuid.uuid4())
    pune_dist, surat_dist = str(uuid.uuid4()), str(uuid.uuid4())
    pmc_id, smc_id = str(uuid.uuid4()), str(uuid.uuid4())
    seg_pune = str(uuid.uuid4())
    seg_surat = str(uuid.uuid4())
    poly = "POLYGON((73.8 18.4, 73.9 18.4, 73.9 18.6, 73.8 18.6, 73.8 18.4))"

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
                        geometry=poly,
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
                        geometry=poly,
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
                        geometry=poly,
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
                        geometry=poly,
                        min_lon=72.6,
                        min_lat=20.9,
                        max_lon=73.2,
                        max_lat=21.4,
                        verification_status="verified",
                    ),
                    AdminRegion(
                        region_id=pmc_id,
                        name="Pune Municipal Corporation",
                        name_key="punemunicipalcorporation",
                        region_type="municipality",
                        admin_level=7,
                        parent_region_id=pune_dist,
                        lgd_code="251530",
                        lgd_match_status="verified",
                        activation_status="active",
                        geometry=poly,
                        min_lon=73.8,
                        min_lat=18.4,
                        max_lon=73.9,
                        max_lat=18.6,
                        verification_status="verified",
                    ),
                    AdminRegion(
                        region_id=smc_id,
                        name="Surat Municipal Corporation",
                        name_key="suratmunicipalcorporation",
                        region_type="municipality",
                        admin_level=7,
                        parent_region_id=surat_dist,
                        lgd_code="300459",
                        lgd_match_status="verified",
                        activation_status="inactive",
                        geometry=poly,
                        min_lon=72.7,
                        min_lat=21.1,
                        max_lon=72.9,
                        max_lat=21.25,
                        verification_status="verified",
                    ),
                    RoadWayMetadata(
                        osm_way_id=550001,
                        name="Fergusson College Road",
                        raw_ref="MH-PUN-FC",
                        normalized_refs="MHPUNFC",
                        search_text="fergusson college road fc road mh pun fc",
                    ),
                    RoadSegment(
                        segment_id=seg_pune,
                        segment_key="way-550001-0",
                        road_name="Fergusson College Road",
                        road_ref="MH-PUN-FC",
                        osm_way_ids="550001",
                        primary_osm_way_id=550001,
                        highway="primary",
                        network_layer="motorable",
                        geometry="LINESTRING(73.841 18.518, 73.842 18.522)",
                        min_lon=73.841,
                        min_lat=18.518,
                        max_lon=73.842,
                        max_lat=18.522,
                        segment_length_m=450.0,
                        state_region_id=mh_id,
                        district_region_id=pune_dist,
                        municipality_region_id=pmc_id,
                        condition="grey",
                        assessment_status="unverified",
                        maintenance_priority="unassessed",
                    ),
                    RoadSegment(
                        segment_id=seg_surat,
                        segment_key="way-550002-0",
                        road_name="Ring Road Surat",
                        road_ref="GJ-SUR-101",
                        osm_way_ids="550002",
                        primary_osm_way_id=550002,
                        highway="primary",
                        network_layer="motorable",
                        geometry="LINESTRING(72.81 21.17, 72.82 21.18)",
                        min_lon=72.81,
                        min_lat=21.17,
                        max_lon=72.82,
                        max_lat=21.18,
                        segment_length_m=520.0,
                        state_region_id=guj_id,
                        district_region_id=surat_dist,
                        municipality_region_id=smc_id,
                        condition="grey",
                        assessment_status="unverified",
                        maintenance_priority="unassessed",
                    ),
                ]
            )
    return {"seg_pune": seg_pune, "seg_surat": seg_surat, "pmc_id": pmc_id, "smc_id": smc_id}


def test_cookie_session_admin_gis_principal_csrf_lookup_and_jurisdiction(app, database):
    seeded = _seed_two_regions_and_roads(database)
    client = app.test_client()

    reg = client.post(
        "/api/departments/register",
        json=make_payload(password="PuneAdmin@2026!", confirm_password="PuneAdmin@2026!"),
    ).get_json()
    dept_id = reg["department"]["department_id"]
    admin_1 = reg["administrators"][0]["administration_id"]

    login_res = client.post(
        "/api/auth/login",
        json={
            "department_id": dept_id,
            "administration_id": admin_1,
            "password": "PuneAdmin@2026!",
        },
    )
    assert login_res.status_code == 200
    csrf_token = login_res.get_json()["csrf_token"]

    # 1. Resolve authoritative GIS principal from cookie session
    prin_res = client.get("/api/v1/gis/principal")
    assert prin_res.status_code == 200
    prin = prin_res.get_json()["data"]["principal"]
    assert prin["auth_transport"] == "cookie_session"
    assert prin["department_id"] == dept_id
    assert seeded["pmc_id"] in prin["authorized_region_ids"]

    # 2. Internal GIS lookup finds Pune road within jurisdiction & excludes Surat road
    lk_pune = client.get("/api/admin/roads/lookup?road_id=MH-PUN-FC").get_json()
    assert lk_pune["available"] is True
    assert lk_pune["found"] is True
    assert lk_pune["source"] == "gis"
    assert lk_pune["segment_id"] == seeded["seg_pune"]
    assert "Fergusson College Road" in lk_pune["location"]

    lk_surat = client.get("/api/admin/roads/lookup?road_id=GJ-SUR-101").get_json()
    assert lk_surat["available"] is True
    assert lk_surat["found"] is False
    assert lk_surat["source"] == "manual"

    # 3. Search via cookie session is scoped server-side to PMC jurisdiction
    srch = client.get("/api/v1/road-segments/search?q=Road").get_json()["data"]
    assert srch["search_mode"] == "administrator_jurisdiction"
    found_ids = {item["segment_id"] for item in srch["items"]}
    assert seeded["seg_pune"] in found_ids
    assert seeded["seg_surat"] not in found_ids

    # 4. Mutating GIS endpoint via cookie requires X-CSRF-Token & blocks out-of-jurisdiction roads
    no_csrf = client.patch(
        f"/api/v1/road-segments/{seeded['seg_pune']}/maintenance",
        json={"work_status": "scheduled", "maintenance_priority": "high"},
    )
    assert no_csrf.status_code == 403

    out_of_scope = client.patch(
        f"/api/v1/road-segments/{seeded['seg_surat']}/maintenance",
        json={"work_status": "scheduled", "maintenance_priority": "high"},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert out_of_scope.status_code == 403

    ok_patch = client.patch(
        f"/api/v1/road-segments/{seeded['seg_pune']}/maintenance",
        json={"work_status": "scheduled", "maintenance_priority": "high", "inspection_notes": "Drainage check"},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert ok_patch.status_code == 200
    assert ok_patch.get_json()["data"]["maintenance_priority"] == "high"
    # Condition remains grey (unassessed) until an engineer inspection occurs
    assert ok_patch.get_json()["data"]["condition"] == "grey"

    # 5. Maintenance queue reflects logged work order
    queue_res = client.get("/api/v1/gis/maintenance")
    assert queue_res.status_code == 200
    assert len(queue_res.get_json()["data"]["items"]) == 1
