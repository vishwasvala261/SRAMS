"""
End-to-end backend tests for SRAMS Phase 2: New Road Inspection Module.

Covers:
- Unauthenticated blocking on all inspection endpoints
- Initiation context auto-populated from authenticated engineer session (IST date/time)
- Draft saving with partial fields & <5 photos, preserving original initiated_at
- Reopening saved draft & ownership isolation (cross-engineer 403 / cross-department 403)
- Photograph upload validation (minimum 5 for submission, extensions, real Pillow image checks, size limits)
- Photograph preview, replacement, and deletion (with disk cleanup)
- Strict conditional validation (Damage Yes/No, Safe/Unsafe, Maintenance deadline vs inspection date, Priority & Justification)
- Submission workflow, duplicate submit guard (409), immutable submitted state
- Per-department atomic Inspection ID generation & rollback safety
- Department admin read-only submitted listing (drafts excluded)
"""

from datetime import timedelta
from io import BytesIO
from pathlib import Path

from PIL import Image
from sqlalchemy import select

from app.models import Department, Inspection, InspectionIdCounter
from app.models.gis import AdminRegion, RoadCorridor, RoadSegment
from .conftest import make_payload


def _make_image_bytes(fmt="PNG", color=(30, 90, 140), size=(64, 64)) -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def _register_and_login_primary_admin(client, overrides=None):
    payload = make_payload(**(overrides or {}))
    reg_res = client.post("/api/departments/register", json=payload)
    assert reg_res.status_code == 201
    reg_data = reg_res.get_json()
    dept_id = reg_data["department"]["department_id"]
    admin_id = reg_data["administrators"][0]["administration_id"]
    login_res = client.post(
        "/api/auth/login",
        json={
            "department_id": dept_id,
            "administration_id": admin_id,
            "password": payload["password"],
        },
    )
    assert login_res.status_code == 200
    csrf_token = login_res.get_json()["csrf_token"]
    return dept_id, admin_id, csrf_token


def _create_engineer(client, csrf_token, overrides=None):
    data = {
        "full_name": "Arjun Mehta",
        "date_of_birth": "1994-06-15",
        "mobile_number": "9876543210",
        "email": "arjun.mehta@example.in",
        "qualification": "B.E. in Civil Engineering",
        "joining_date": "2026-11-27",
    }
    if overrides:
        data.update(overrides)
    res = client.post(
        "/api/admin/engineers",
        json=data,
        headers={"X-CSRF-Token": csrf_token},
    )
    assert res.status_code == 201
    body = res.get_json()
    created = body["engineer"]
    return created["department_id"], created["engineer_id"], body["credentials"]["temporary_password"]


def _login_engineer(client, dept_id, eng_id, password):
    res = client.post(
        "/api/engineer/auth/login",
        json={
            "department_id": dept_id,
            "engineer_id": eng_id,
            "password": password,
        },
    )
    assert res.status_code == 200
    return res.get_json()["csrf_token"]


def _setup_two_engineers(app):
    """Create Dept A (with 2 engineers) and Dept B (with 1 engineer) and return separate test clients."""
    admin_client = app.test_client()
    dept_a, _, admin_a_csrf = _register_and_login_primary_admin(admin_client)
    _, eng_a1, pw_a1 = _create_engineer(
        admin_client, admin_a_csrf, {"full_name": "Rohan Kulkarni", "email": "rohan@pune.in"}
    )
    _, eng_a2, pw_a2 = _create_engineer(
        admin_client,
        admin_a_csrf,
        {"full_name": "Neha Patil", "email": "neha@pune.in", "mobile_number": "9876501122"},
    )

    admin_b_client = app.test_client()
    dept_b, _, admin_b_csrf = _register_and_login_primary_admin(
        admin_b_client,
        {
            "department_name": "Surat Roads & Bridges",
            "state_id": "24",
            "district_id": "459",
            "governing_body_id": "300459",
            "official_email": "roads@surat.example.in",
        },
    )
    _, eng_b1, pw_b1 = _create_engineer(
        admin_b_client,
        admin_b_csrf,
        {"full_name": "Kiran Patel", "email": "kiran@surat.in", "mobile_number": "9898012345"},
    )

    c_a1 = app.test_client()
    csrf_a1 = _login_engineer(c_a1, dept_a, eng_a1, pw_a1)

    c_a2 = app.test_client()
    csrf_a2 = _login_engineer(c_a2, dept_a, eng_a2, pw_a2)

    c_b1 = app.test_client()
    csrf_b1 = _login_engineer(c_b1, dept_b, eng_b1, pw_b1)

    return {
        "dept_a": dept_a,
        "dept_b": dept_b,
        "admin_a_client": admin_client,
        "admin_b_client": admin_b_client,
        "eng_a1": (c_a1, eng_a1, csrf_a1),
        "eng_a2": (c_a2, eng_a2, csrf_a2),
        "eng_b1": (c_b1, eng_b1, csrf_b1),
    }


def _complete_payload(**overrides):
    data = {
        "road_id": "MH-PUN-R042",
        "road_name": "FC Road Sector 4",
        "road_location": "Near Goodluck Chowk, Shivajinagar, Pune",
        "additional_location_details": "Eastbound lane near pedestrian crossing",
        "is_damage_present": True,
        "damage_types": ["Potholes", "Edge Damage"],
        "damage_severity": "Severe",
        "other_damage_type": "",
        "damage_remarks": "Deep potholes observed along shoulder.",
        "safety_condition": "Unsafe",
        "safety_hazards": ["Waterlogging", "Dangerous Road Edges"],
        "other_safety_hazard": "",
        "safety_remarks": "Standing water concealing road shoulder drop-off.",
        "proposed_maintenance_action": "Surface Resurfacing",
        "other_maintenance_action": "",
        "proposed_maintenance_deadline": "2026-12-20",
        "maintenance_remarks": "Coordinate nighttime milling and resurfacing.",
        "recommended_priority": "High",
        "priority_justification": "Heavy arterial traffic with active safety hazards near school zone.",
    }
    data.update(overrides)
    return data


def _upload_sample_photos(client, csrf_token, inspection_id, count=5, fmt="JPEG"):
    ext = "jpg" if fmt == "JPEG" else fmt.lower()
    files = [
        (BytesIO(_make_image_bytes(fmt=fmt, color=(10 + idx * 20, 60, 120))), f"road_{idx}.{ext}")
        for idx in range(count)
    ]
    return client.post(
        f"/api/engineer/inspections/{inspection_id}/photos",
        data={"photographs": files},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf_token},
    )


def test_unauthenticated_requests_are_blocked(client):
    assert client.get("/api/engineer/inspections/init").status_code == 401
    assert client.get("/api/engineer/inspections").status_code == 401
    assert client.post("/api/engineer/inspections/draft", json={}).status_code == 401
    assert client.get("/api/admin/inspections").status_code == 401


def test_init_context_uses_authenticated_session_and_ist_clock(app, clock):
    env = _setup_two_engineers(app)
    c_a1, eng_a1, _ = env["eng_a1"]

    res = c_a1.get("/api/engineer/inspections/init")
    assert res.status_code == 200
    ctx = res.get_json()["context"]
    assert ctx["engineer_id"] == eng_a1
    assert ctx["engineer_name"] == "Rohan Kulkarni"
    assert ctx["department_id"] == env["dept_a"]
    assert ctx["department_name"] == "Pune Road Infrastructure Department"
    assert ctx["inspection_date"] == "2026-12-07"
    assert ctx["inspection_time"] == "11:30"


def test_draft_preserves_initiation_timestamp_and_reopens_cleanly(app, clock):
    env = _setup_two_engineers(app)
    c_a1, eng_a1, csrf_a1 = env["eng_a1"]

    # Create incomplete draft with <5 photos and spoofed identity fields (must be ignored)
    create_res = c_a1.post(
        "/api/engineer/inspections/draft",
        json={
            "engineer_id": "FAKE-ENG",
            "department_id": "FAKE-DEPT",
            "road_id": "RD-101",
            "road_location": "JM Road Stretch",
            "is_damage_present": True,
            "damage_types": ["Potholes"],
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert create_res.status_code == 200
    draft = create_res.get_json()["inspection"]
    insp_id = draft["inspection_id"]
    assert insp_id.startswith("INSP-26MH-")
    assert draft["status"] == "DRAFT"
    assert draft["engineer_id"] == eng_a1
    assert draft["department_id"] == env["dept_a"]
    assert draft["inspection_date"] == "2026-12-07"
    assert draft["inspection_time"] == "11:30"

    # Upload 2 photos (<5 allowed in draft)
    upload_res = _upload_sample_photos(c_a1, csrf_a1, insp_id, count=2, fmt="PNG")
    assert upload_res.status_code == 200
    assert upload_res.get_json()["inspection"]["photo_count"] == 2

    # Advance clock by 2 hours and update draft: original initiated date/time MUST NOT change
    clock.moment = clock.moment + timedelta(hours=2)
    update_res = c_a1.post(
        "/api/engineer/inspections/draft",
        json={
            "inspection_id": insp_id,
            "road_id": "RD-101",
            "road_location": "JM Road Stretch Updated",
            "is_damage_present": False,
            "damage_types": ["Potholes"],  # must be cleared automatically because No
            "damage_severity": "Severe",
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert update_res.status_code == 200
    updated = update_res.get_json()["inspection"]
    assert updated["inspection_date"] == "2026-12-07"
    assert updated["inspection_time"] == "11:30"
    assert updated["is_damage_present"] is False
    assert updated["damage_types"] == []
    assert updated["damage_severity"] == ""
    assert updated["photo_count"] == 2

    # Reopen draft via GET
    get_res = c_a1.get(f"/api/engineer/inspections/{insp_id}")
    assert get_res.status_code == 200
    assert get_res.get_json()["inspection"]["road_location"] == "JM Road Stretch Updated"


def test_photo_validation_replace_delete_and_storage_abstraction(app):
    env = _setup_two_engineers(app)
    c_a1, _, csrf_a1 = env["eng_a1"]

    draft_res = c_a1.post(
        "/api/engineer/inspections/draft",
        json={"road_id": "RD-PHOTO-1"},
        headers={"X-CSRF-Token": csrf_a1},
    )
    insp_id = draft_res.get_json()["inspection"]["inspection_id"]

    # Reject non-supported extension (.txt / .pdf)
    bad_ext = c_a1.post(
        f"/api/engineer/inspections/{insp_id}/photos",
        data={"photographs": (BytesIO(b"not an image"), "notes.txt")},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert bad_ext.status_code == 400

    # Reject disguised non-image with .jpg extension
    fake_jpg = c_a1.post(
        f"/api/engineer/inspections/{insp_id}/photos",
        data={"photographs": (BytesIO(b"<html>bad</html>"), "evil.jpg")},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert fake_jpg.status_code == 400

    # Reject oversized image (>5 MB)
    app.extensions["srams"]["inspections"]._max_photo_size_bytes = 1024
    too_big = c_a1.post(
        f"/api/engineer/inspections/{insp_id}/photos",
        data={"photographs": (BytesIO(_make_image_bytes(size=(500, 500))), "large.png")},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert too_big.status_code == 400
    app.extensions["srams"]["inspections"]._max_photo_size_bytes = 5 * 1024 * 1024

    # Upload 2 valid WEBP + JPEG images
    up_res = _upload_sample_photos(c_a1, csrf_a1, insp_id, count=2, fmt="WEBP")
    assert up_res.status_code == 200
    insp_data = up_res.get_json()["inspection"]
    assert insp_data["photo_count"] == 2
    first_photo = insp_data["photographs"][0]
    second_photo = insp_data["photographs"][1]
    # Ensure no filesystem paths leaked
    assert "stored_filename" not in first_photo
    assert "storage" not in first_photo["url"]

    # Preview binary stream works
    img_res = c_a1.get(first_photo["url"])
    assert img_res.status_code == 200
    assert img_res.mimetype == "image/webp"

    # Replace first photo with PNG
    rep_res = c_a1.put(
        f"/api/engineer/inspections/{insp_id}/photos/{first_photo['photo_id']}",
        data={"photograph": (BytesIO(_make_image_bytes(fmt="PNG")), "replaced.png")},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert rep_res.status_code == 200
    assert rep_res.get_json()["inspection"]["photographs"][0]["mime_type"] == "image/png"

    # Delete second photo
    del_res = c_a1.delete(
        f"/api/engineer/inspections/{insp_id}/photos/{second_photo['photo_id']}",
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert del_res.status_code == 200
    assert del_res.get_json()["inspection"]["photo_count"] == 1


def test_strict_submission_validation_and_minimum_five_photos(app):
    env = _setup_two_engineers(app)
    c_a1, _, csrf_a1 = env["eng_a1"]

    draft_res = c_a1.post(
        "/api/engineer/inspections/draft",
        json=_complete_payload(),
        headers={"X-CSRF-Token": csrf_a1},
    )
    insp_id = draft_res.get_json()["inspection"]["inspection_id"]

    # Upload only 4 photos -> submission must fail
    _upload_sample_photos(c_a1, csrf_a1, insp_id, count=4)
    sub_4 = c_a1.post(
        f"/api/engineer/inspections/{insp_id}/submit",
        json=_complete_payload(),
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert sub_4.status_code == 400
    assert "photographs" in sub_4.get_json()["error"]["fields"]

    # Conditional validation: Unsafe without safety_remarks fails
    sub_unsafe = c_a1.post(
        f"/api/engineer/inspections/{insp_id}/submit",
        json=_complete_payload(safety_remarks=""),
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert sub_unsafe.status_code == 400
    assert "safety_remarks" in sub_unsafe.get_json()["error"]["fields"]

    # Deadline before inspection date fails
    sub_early_deadline = c_a1.post(
        f"/api/engineer/inspections/{insp_id}/submit",
        json=_complete_payload(proposed_maintenance_deadline="2026-12-06"),
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert sub_early_deadline.status_code == 400
    assert "proposed_maintenance_deadline" in sub_early_deadline.get_json()["error"]["fields"]

    # Add 5th photo and submit valid inspection (also verify Low priority stays Low even when Unsafe)
    _upload_sample_photos(c_a1, csrf_a1, insp_id, count=1)
    sub_ok = c_a1.post(
        f"/api/engineer/inspections/{insp_id}/submit",
        json=_complete_payload(recommended_priority="Low"),
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert sub_ok.status_code == 200
    submitted = sub_ok.get_json()["inspection"]
    assert submitted["status"] == "SUBMITTED"
    assert submitted["safety_condition"] == "Unsafe"
    assert submitted["recommended_priority"] == "Low"
    assert submitted["calculated_priority"] is None
    assert submitted["submitted_at"] is not None

    # Duplicate submission blocked (409) & draft save blocked (409)
    dup_sub = c_a1.post(
        f"/api/engineer/inspections/{insp_id}/submit",
        json=_complete_payload(),
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert dup_sub.status_code == 409
    edit_after = c_a1.post(
        "/api/engineer/inspections/draft",
        json={"inspection_id": insp_id, "road_id": "TAMPER"},
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert edit_after.status_code == 409


def test_actual_gps_submission_persists_distance_and_review_status(app, clock, database):
    env = _setup_two_engineers(app)
    client, _engineer_id, csrf = env["eng_a1"]

    draft_response = client.post(
        "/api/engineer/inspections/draft",
        json=_complete_payload(),
        headers={"X-CSRF-Token": csrf},
    )
    assert draft_response.status_code == 200
    inspection_id = draft_response.get_json()["inspection"]["inspection_id"]

    # This is an isolated SQLite fixture; give the draft a scheduled coordinate so
    # submission can verify assigned-versus-actual distance without live data.
    with database.session() as session, session.begin():
        record = session.execute(
            select(Inspection).where(Inspection.inspection_id == inspection_id)
        ).scalar_one()
        record.latitude = 18.52
        record.longitude = 73.85

    _upload_sample_photos(client, csrf, inspection_id, count=5)
    invalid = client.post(
        f"/api/engineer/inspections/{inspection_id}/submit",
        json=_complete_payload(
            actual_latitude=91,
            actual_longitude=73.85,
            actual_gps_accuracy_m=8.5,
            actual_location_captured_at="2026-12-07T12:00:00+05:30",
            actual_location_source="gps",
        ),
        headers={"X-CSRF-Token": csrf},
    )
    assert invalid.status_code == 400
    assert "actual_latitude" in invalid.get_json()["error"]["fields"]

    submitted = client.post(
        f"/api/engineer/inspections/{inspection_id}/submit",
        json=_complete_payload(
            actual_latitude=18.5201,
            actual_longitude=73.8501,
            actual_gps_accuracy_m=8.5,
            actual_location_captured_at="2026-12-07T12:00:00+05:30",
            actual_location_source="gps",
        ),
        headers={"X-CSRF-Token": csrf},
    )
    assert submitted.status_code == 200, submitted.get_json()
    result = submitted.get_json()["inspection"]
    assert result["actual_latitude"] == 18.5201
    assert result["actual_longitude"] == 73.8501
    assert result["actual_gps_accuracy_m"] == 8.5
    assert result["actual_location_source"] == "gps"
    assert result["assigned_actual_distance_m"] is not None
    assert 0 < result["assigned_actual_distance_m"] < 100
    assert result["actual_location_review_status"] == "WITHIN_THRESHOLD"

    with database.session() as session:
        persisted = session.execute(
            select(Inspection).where(Inspection.inspection_id == inspection_id)
        ).scalar_one()
        assert persisted.actual_location_review_status == "WITHIN_THRESHOLD"
        assert persisted.actual_location_captured_at is not None


def test_no_maintenance_required_allows_omitted_deadline(app):
    env = _setup_two_engineers(app)
    c_a1, _, csrf_a1 = env["eng_a1"]

    draft_res = c_a1.post(
        "/api/engineer/inspections/draft",
        json={"road_id": "RD-SAFE-09"},
        headers={"X-CSRF-Token": csrf_a1},
    )
    insp_id = draft_res.get_json()["inspection"]["inspection_id"]
    _upload_sample_photos(c_a1, csrf_a1, insp_id, count=5)

    sub_res = c_a1.post(
        f"/api/engineer/inspections/{insp_id}/submit",
        json=_complete_payload(
            is_damage_present=False,
            damage_types=[],
            damage_severity="",
            safety_condition="Safe",
            safety_hazards=[],
            safety_remarks="",
            proposed_maintenance_action="No Maintenance Required",
            proposed_maintenance_deadline="",
            recommended_priority="Low",
            priority_justification="Surface condition is intact with no hazards observed.",
        ),
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert sub_res.status_code == 200
    data = sub_res.get_json()["inspection"]
    assert data["proposed_maintenance_deadline"] == ""
    assert data["is_damage_present"] is False
    assert data["safety_condition"] == "Safe"


def test_cross_engineer_and_admin_department_isolation_plus_sequence_numbering(app, database):
    env = _setup_two_engineers(app)
    c_a1, _, csrf_a1 = env["eng_a1"]
    c_a2, _, csrf_a2 = env["eng_a2"]
    c_b1, _, csrf_b1 = env["eng_b1"]

    # Engineer A1 creates a draft and submits another inspection
    d1 = c_a1.post(
        "/api/engineer/inspections/draft",
        json={"road_id": "RD-DRAFT-ONLY"},
        headers={"X-CSRF-Token": csrf_a1},
    ).get_json()["inspection"]["inspection_id"]

    d2 = c_a1.post(
        "/api/engineer/inspections/draft",
        json=_complete_payload(road_id="RD-SUBMITTED-2"),
        headers={"X-CSRF-Token": csrf_a1},
    ).get_json()["inspection"]["inspection_id"]
    _upload_sample_photos(c_a1, csrf_a1, d2, count=5)
    assert c_a1.post(
        f"/api/engineer/inspections/{d2}/submit",
        json=_complete_payload(road_id="RD-SUBMITTED-2"),
        headers={"X-CSRF-Token": csrf_a1},
    ).status_code == 200

    # Department A sequence incremented 0001 -> 0002; Department B starts at 0001
    assert d1 == "INSP-26MH-0001"
    assert d2 == "INSP-26MH-0002"
    db1 = c_b1.post(
        "/api/engineer/inspections/draft",
        json={"road_id": "GJ-SURAT-1"},
        headers={"X-CSRF-Token": csrf_b1},
    ).get_json()["inspection"]["inspection_id"]
    assert db1 == "INSP-26GJ-0001"

    # Engineer A2 (same department) and Engineer B1 (other department) cannot access A1's draft
    assert c_a2.get(f"/api/engineer/inspections/{d1}").status_code == 403
    assert c_b1.get(f"/api/engineer/inspections/{d1}").status_code == 403
    assert (
        c_a2.post(
            f"/api/engineer/inspections/{d1}/submit",
            json=_complete_payload(),
            headers={"X-CSRF-Token": csrf_a2},
        ).status_code
        == 403
    )

    # Admin A sees ONLY Department A's SUBMITTED inspection (not draft d1, not Dept B)
    admin_a_list = env["admin_a_client"].get("/api/admin/inspections")
    assert admin_a_list.status_code == 200
    items_a = admin_a_list.get_json()["inspections"]
    assert [item["inspection_id"] for item in items_a] == [d2]

    # Admin B sees zero submitted inspections (db1 is still a draft)
    admin_b_list = env["admin_b_client"].get("/api/admin/inspections")
    assert admin_b_list.status_code == 200
    assert admin_b_list.get_json()["inspections"] == []

    # Admin A can read photo of submitted d2, not draft d1
    photo_id_d2 = items_a[0]["photographs"][0]["photo_id"]
    assert env["admin_a_client"].get(f"/api/admin/inspections/{d2}/photos/{photo_id_d2}").status_code == 200
    assert env["admin_b_client"].get(f"/api/admin/inspections/{d2}/photos/{photo_id_d2}").status_code == 404

    # Admin A can fetch full detail of submitted d2 (without fabricated assignment info); draft & cross-dept return 404
    detail_a = env["admin_a_client"].get(f"/api/admin/inspections/{d2}")
    assert detail_a.status_code == 200
    detail_payload = detail_a.get_json()["inspection"]
    assert detail_payload["inspection_id"] == d2
    assert detail_payload["additional_location_details"] == "Eastbound lane near pedestrian crossing"
    assert detail_payload["recommended_priority"] == "High"
    assert detail_payload["photo_count"] == 5
    assert "assignment" not in detail_payload
    assert env["admin_a_client"].get(f"/api/admin/inspections/{d1}").status_code == 404
    assert env["admin_b_client"].get(f"/api/admin/inspections/{d2}").status_code == 404

    # Verify DB counter row
    with database.session() as session:
        ctr = session.execute(
            select(InspectionIdCounter).where(InspectionIdCounter.department_id == env["dept_a"])
        ).scalar_one()
        assert ctr.last_sequence == 2
        insp_rows = session.execute(
            select(Inspection).where(Inspection.department_id == env["dept_a"])
        ).scalars().all()
        assert len(insp_rows) == 2


def test_draft_with_road_segment_id_verifies_department_and_uploads_photo(app, database):
    env = _setup_two_engineers(app)
    client, _engineer_id, csrf = env["eng_a1"]

    with database.session() as session, session.begin():
        dept = session.execute(
            select(Department).where(Department.department_id == env["dept_a"])
        ).scalar_one()
        region_id = "region-insp-seg-test"
        corridor_id = "COR-INSP-SEG-1"
        segment_id = "seg-insp-test-1"
        session.add(
            AdminRegion(
                region_id=region_id,
                name="Test City Municipal Corporation",
                name_key="testcity",
                region_type="municipality",
                lgd_code=dept.governing_body_id,
                geometry="POLYGON ((73.80 18.40, 73.90 18.40, 73.90 18.60, 73.80 18.60, 73.80 18.40))",
                min_lon=73.80,
                min_lat=18.40,
                max_lon=73.90,
                max_lat=18.60,
                verification_status="verified",
                activation_status="active",
            )
        )
        session.add(
            RoadCorridor(
                road_id=corridor_id,
                region_id=region_id,
                municipality_region_id=region_id,
                road_name="MG Road",
            )
        )
        session.add(
            RoadSegment(
                segment_id=segment_id,
                segment_key="seg-insp-test-1-key",
                osm_way_ids="1001",
                primary_osm_way_id=1001,
                highway="primary",
                road_id=corridor_id,
                road_name="MG Road",
                municipality_region_id=region_id,
                geometry="LINESTRING (73.84 18.52, 73.86 18.52)",
                min_lon=73.84,
                min_lat=18.52,
                max_lon=73.86,
                max_lat=18.52,
                segment_length_m=200.0,
                active=True,
                network_layer="motorable",
            )
        )

    draft_response = client.post(
        "/api/engineer/inspections/draft",
        json={
            "road_segment_id": segment_id,
            "road_id": corridor_id,
            "road_name": "MG Road",
            "road_location": "MG Road · 18.520000, 73.850000",
            "latitude": 18.52,
            "longitude": 73.85,
            "location_match_status": "matched",
            "location_source": "map_pin",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert draft_response.status_code == 200, draft_response.get_json()
    inspection = draft_response.get_json()["inspection"]
    assert inspection["road_segment_id"] == segment_id
    inspection_id = inspection["inspection_id"]

    upload_res = _upload_sample_photos(client, csrf, inspection_id, count=1, fmt="PNG")
    assert upload_res.status_code == 200, upload_res.get_json()
    assert upload_res.get_json()["inspection"]["photo_count"] == 1
