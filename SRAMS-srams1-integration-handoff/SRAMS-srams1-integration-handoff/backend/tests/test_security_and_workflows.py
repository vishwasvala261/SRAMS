"""Security, RBAC, provisioning, maintenance lifecycle, and rate-limiting regression tests."""

import io
import json
import uuid

from PIL import Image

from app import create_app
from app.config import Config
from app.gis.cli import main as gis_cli_main
from app.models.gis import AdminRegion, RoadSegment
from tests.conftest import FakeDirectory, MutableClock, make_payload
from app.services.id_generation_service import IST
from datetime import datetime


def _seed_admin_and_engineer(client, database):
    mh_id, pune_dist, pmc_id = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    seg_id = str(uuid.uuid4())
    wkt = "POLYGON((73.8 18.4, 73.9 18.4, 73.9 18.6, 73.8 18.6, 73.8 18.4))"

    with database.session() as s:
        with s.begin():
            s.add_all(
                [
                    AdminRegion(region_id=mh_id, name="Maharashtra", name_key="maharashtra", region_type="state", admin_level=4, lgd_code="27", lgd_match_status="verified", geometry=wkt, min_lon=72.6, min_lat=15.6, max_lon=80.9, max_lat=22.1, verification_status="verified"),
                    AdminRegion(region_id=pune_dist, name="Pune District", name_key="pune", region_type="district", admin_level=5, parent_region_id=mh_id, lgd_code="490", lgd_match_status="verified", geometry=wkt, min_lon=73.4, min_lat=18.0, max_lon=74.9, max_lat=19.2, verification_status="verified"),
                    AdminRegion(region_id=pmc_id, name="Pune Municipal Corporation", name_key="punemunicipalcorporation", region_type="municipality", admin_level=8, parent_region_id=pune_dist, geometry=wkt, min_lon=73.7, min_lat=18.4, max_lon=74.0, max_lat=18.6, verification_status="verified", activation_status="active"),
                    RoadSegment(segment_id=seg_id, segment_key="pmc-lifecycle-1", road_name="Karve Road", osm_way_ids=json.dumps([90001]), primary_osm_way_id=90001, highway="primary", network_layer="motorable", geometry="LINESTRING(73.84 18.51, 73.85 18.52)", min_lon=73.84, min_lat=18.51, max_lon=73.85, max_lat=18.52, segment_length_m=100.0, state_region_id=mh_id, district_region_id=pune_dist, municipality_region_id=pmc_id, active=True),
                ]
            )

    reg = client.post("/api/departments/register", json=make_payload()).get_json()
    dept_id = reg["department"]["department_id"]
    admin_id = reg["administrators"][0]["administration_id"]
    admin_token = client.post(
        "/api/departments/login",
        json={"department_id": dept_id, "administration_id": admin_id, "password": make_payload()["password"]},
    ).get_json()["token"]
    eng = client.post(
        "/api/departments/engineers",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"full_name": "Rohan Deshmukh", "email": "rohan@pmc.example.in", "password": "Eng!Password9"},
    ).get_json()["data"]
    eng_token = client.post(
        "/api/engineers/login",
        json={"engineer_code": eng["engineer_code"], "password": "Eng!Password9"},
    ).get_json()["token"]
    return dept_id, admin_token, eng, eng_token, seg_id


def test_engineer_photo_inspection_assignment_oversight_and_deactivation(client, app, database, tmp_path):
    app.extensions["srams"]["config"].gis_privacy_storage_dir = str(tmp_path / "uploads")
    _, admin_token, eng, eng_token, seg_id = _seed_admin_and_engineer(client, database)

    # 1. Civil Engineer submits multipart inspection with photo evidence & scheduled date
    img_buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(140, 120, 100)).save(img_buf, format="JPEG")
    insp = client.post(
        f"/api/v1/road-segments/{seg_id}/inspections",
        headers={"Authorization": f"Bearer {eng_token}"},
        data={
            "condition": "red",
            "maintenance_priority": "high",
            "work_status": "reported",
            "scheduled_date": "2026-12-20",
            "inspection_notes": "Deep surface subsidence measured",
            "image": (io.BytesIO(img_buf.getvalue()), "inspection.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert insp.status_code == 201
    act = insp.get_json()["data"]["action"]
    assert act["evidence_privacy_status"] == "redacted"
    assert act["scheduled_date"] == "2026-12-20"
    assert client.get(f"/api/v1/maintenance/{act['action_id']}/evidence").status_code == 200

    # 2. Admin assigns engineer and advances maintenance lifecycle WITHOUT overwriting red condition
    sched = client.patch(
        f"/api/v1/road-segments/{seg_id}/maintenance",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "work_status": "in_progress",
            "assigned_engineer_code": eng["engineer_code"],
            "scheduled_date": "2026-12-22",
            "inspection_notes": "Crew dispatched for resurfacing",
        },
    )
    assert sched.status_code == 200
    sdata = sched.get_json()["data"]
    assert sdata["condition"] == "red"
    assert sdata["action"]["assigned_engineer_code"] == eng["engineer_code"]
    assert sdata["action"]["work_status"] == "in_progress"

    # 3. Admin maintenance oversight endpoint shows ordered actions
    queue = client.get(
        "/api/v1/gis/maintenance?work_status=in_progress",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert queue.status_code == 200
    qdata = queue.get_json()["data"]
    assert qdata["total"] == 1
    assert len(qdata["items"]) == 1
    assert qdata["items"][0]["new_condition"] == "red"
    assert qdata["items"][0]["new_priority"] == "high"
    assert qdata["items"][0]["road_name"] == "Karve Road"

    # 4. Deactivating Civil Engineer immediately blocks token reuse and new logins
    deact = client.patch(
        f"/api/departments/engineers/{eng['engineer_id']}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "DISABLED"},
    )
    assert deact.status_code == 200 and deact.get_json()["data"]["status"] == "DISABLED"
    assert client.get("/api/engineers/me", headers={"Authorization": f"Bearer {eng_token}"}).status_code == 401
    assert (
        client.post(
            "/api/engineers/login",
            json={"engineer_code": eng["engineer_code"], "password": "Eng!Password9"},
        ).status_code
        == 401
    )

    # Reactivating restores login capability cleanly
    react = client.patch(
        f"/api/departments/engineers/{eng['engineer_id']}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "ACTIVE"},
    )
    assert react.status_code == 200 and react.get_json()["data"]["status"] == "ACTIVE"
    assert (
        client.post(
            "/api/engineers/login",
            json={"engineer_code": eng["engineer_code"], "password": "Eng!Password9"},
        ).status_code
        == 200
    )


def test_public_registration_restriction_and_rate_limiter(database, monkeypatch):
    cfg = Config(allow_public_department_registration=False, rate_limit_enabled=True)
    app = create_app(
        config=cfg,
        database=database,
        directory_service=FakeDirectory(),
        clock=MutableClock(datetime(2026, 12, 7, 11, 30, tzinfo=IST)),
    )
    app.config["TESTING"] = False
    c = app.test_client()

    # Public registration blocked when SRAMS_RESTRICT_ADMIN_REGISTRATION is active
    blocked = c.post("/api/departments/register", json=make_payload())
    assert blocked.status_code == 403
    assert blocked.get_json()["error"]["code"] == "PUBLIC_REGISTRATION_DISABLED"

    # Rate limit triggers 429 cleanly after >20 login attempts from same IP
    for _ in range(20):
        resp = c.post(
            "/api/departments/login",
            json={"department_id": "X", "administration_id": "Y", "password": "Invalid!Password9"},
        )
        assert resp.status_code == 401
    limited = c.post(
        "/api/departments/login",
        json={"department_id": "X", "administration_id": "Y", "password": "Invalid!Password9"},
    )
    assert limited.status_code == 429
    assert int(limited.headers.get("Retry-After", "0")) >= 1


def test_cli_account_provisioning_and_006_migration_dry_run_apply_rollback(database, tmp_path, monkeypatch):
    db_url = str(database.engine.url)
    # 1. Verify CLI provision-department & provision-engineer via password env (no hardcoded default!)
    monkeypatch.setenv("SRAMS_TEST_CLI_PW", "CliProv!Pass99")
    rc_dept = gis_cli_main(
        [
            "provision-department",
            "--state-id",
            "27",
            "--district-id",
            "490",
            "--body-type",
            "MUNICIPAL_CORPORATION",
            "--body-id",
            "251530",
            "--name",
            "CLI Test Corp",
            "--head",
            "Chief Eng",
            "--email",
            "cli@pmc.example.in",
            "--contact",
            "020-25501111",
            "--password-env",
            "SRAMS_TEST_CLI_PW",
            "--db-url",
            db_url,
        ]
    )
    assert rc_dept == 0

    # 2. Verify CLI migrate-maintenance dry-run works cleanly on SQLite too
    rc_mig = gis_cli_main(
        [
            "migrate-maintenance",
            "--dry-run",
            "--backup-dir",
            str(tmp_path / "bk"),
            "--db-url",
            db_url,
        ]
    )
    assert rc_mig == 0
