"""
End-to-end backend tests for SRAMS Administration <-> Engineer Inspection Integration:
  A. Administrator scheduling (Primary + Non-Primary Admin, department scoping, validation, history, notifications)
  B. Duplicate active road assignment prevention & release upon completion + normalization + concurrency
  C. Engineer assignment viewing, editing, same-dept reassignment, start action (does not complete), isolation
  D. Inspection workflow integration (scheduled prefill, draft preservation, failed submit does not complete,
     successful submit completes atomically + duplicate protection, independent inspections + active warning)
  E. Deadline status calculations (Pending Upcoming/Missed, Completed On Time / exact / Missed)
  F. In-app notifications (create, update, reassign, admin completion, mark read, read-all, cross-engineer block)
  G. Road GIS Lookup adapter fallback (unconfigured vs configured HTTP response)
"""

from datetime import datetime, timedelta
from io import BytesIO
from threading import Barrier, Thread

from PIL import Image
from sqlalchemy import select

from app.models import (
    ASSIGNMENT_STATUS_COMPLETED,
    ASSIGNMENT_STATUS_PENDING,
    AssignmentActivityHistory,
    Inspection,
    InspectionAssignment,
    Notification,
)
from app.models.gis import AdminRegion
from app.services.id_generation_service import IST
from .conftest import make_payload


def _make_img(color=(20, 80, 120)) -> BytesIO:
    buf = BytesIO()
    Image.new("RGB", (64, 64), color=color).save(buf, format="JPEG")
    buf.seek(0)
    return buf


def _setup_departments_and_users(app):
    # Dept A: Primary Admin (1), Secondary Admin (2), Engineers A1 & A2
    reg_a_client = app.test_client()
    payload_a = make_payload()
    reg_a = reg_a_client.post("/api/departments/register", json=payload_a)
    assert reg_a.status_code == 201
    reg_a_data = reg_a.get_json()
    dept_a = reg_a_data["department"]["department_id"]
    admin_a1_id = reg_a_data["administrators"][0]["administration_id"]
    admin_a2_id = reg_a_data["administrators"][1]["administration_id"]

    c_admin_a1 = app.test_client()
    csrf_a1 = c_admin_a1.post(
        "/api/auth/login",
        json={"department_id": dept_a, "administration_id": admin_a1_id, "password": payload_a["password"]},
    ).get_json()["csrf_token"]

    c_admin_a2 = app.test_client()
    csrf_a2 = c_admin_a2.post(
        "/api/auth/login",
        json={"department_id": dept_a, "administration_id": admin_a2_id, "password": payload_a["password"]},
    ).get_json()["csrf_token"]

    r1 = c_admin_a1.post(
        "/api/admin/engineers",
        json={
            "full_name": "Rohan Kulkarni",
            "date_of_birth": "1994-05-12",
            "mobile_number": "9876543210",
            "email": "rohan.k@pune.in",
            "qualification": "B.E. in Civil Engineering",
            "joining_date": "2026-11-27",
        },
        headers={"X-CSRF-Token": csrf_a1},
    ).get_json()
    eng_a1_id = r1["engineer"]["engineer_id"]
    eng_a1_pw = r1["credentials"]["temporary_password"]

    r2 = c_admin_a1.post(
        "/api/admin/engineers",
        json={
            "full_name": "Neha Patil",
            "date_of_birth": "1993-08-22",
            "mobile_number": "9876543211",
            "email": "neha.p@pune.in",
            "qualification": "M.Tech in Highway Engineering",
            "joining_date": "2026-11-27",
        },
        headers={"X-CSRF-Token": csrf_a1},
    ).get_json()
    eng_a2_id = r2["engineer"]["engineer_id"]
    eng_a2_pw = r2["credentials"]["temporary_password"]

    c_eng_a1 = app.test_client()
    eng_a1_csrf = c_eng_a1.post(
        "/api/engineer/auth/login",
        json={"department_id": dept_a, "engineer_id": eng_a1_id, "password": eng_a1_pw},
    ).get_json()["csrf_token"]

    c_eng_a2 = app.test_client()
    eng_a2_csrf = c_eng_a2.post(
        "/api/engineer/auth/login",
        json={"department_id": dept_a, "engineer_id": eng_a2_id, "password": eng_a2_pw},
    ).get_json()["csrf_token"]

    # Dept B: Admin B1 & Engineer B1
    c_admin_b = app.test_client()
    payload_b = make_payload(
        department_name="Surat Roads Division",
        state_id="24",
        district_id="459",
        governing_body_id="300459",
        official_email="roads@surat.example.in",
    )
    reg_b = c_admin_b.post("/api/departments/register", json=payload_b).get_json()
    dept_b = reg_b["department"]["department_id"]
    admin_b1_id = reg_b["administrators"][0]["administration_id"]
    csrf_b = c_admin_b.post(
        "/api/auth/login",
        json={"department_id": dept_b, "administration_id": admin_b1_id, "password": payload_b["password"]},
    ).get_json()["csrf_token"]

    rb1 = c_admin_b.post(
        "/api/admin/engineers",
        json={
            "full_name": "Kiran Patel",
            "date_of_birth": "1992-03-10",
            "mobile_number": "9898012345",
            "email": "kiran@surat.in",
            "qualification": "B.Tech in Civil Engineering",
            "joining_date": "2026-11-27",
        },
        headers={"X-CSRF-Token": csrf_b},
    ).get_json()
    eng_b1_id = rb1["engineer"]["engineer_id"]

    return {
        "dept_a": dept_a,
        "dept_b": dept_b,
        "admin_a1": (c_admin_a1, admin_a1_id, csrf_a1),
        "admin_a2": (c_admin_a2, admin_a2_id, csrf_a2),
        "admin_b": (c_admin_b, admin_b1_id, csrf_b),
        "eng_a1": (c_eng_a1, eng_a1_id, eng_a1_csrf),
        "eng_a2": (c_eng_a2, eng_a2_id, eng_a2_csrf),
        "eng_b1_id": eng_b1_id,
    }


def _complete_report_payload(**overrides):
    data = {
        "road_id": "MH-PUN-101",
        "road_name": "FC Road",
        "road_location": "Goodluck Chowk",
        "additional_location_details": "Main carriageway",
        "is_damage_present": True,
        "damage_types": ["Potholes"],
        "damage_severity": "Moderate",
        "damage_remarks": "Surface pothole cluster.",
        "safety_condition": "Safe",
        "safety_remarks": "No immediate hazards.",
        "proposed_maintenance_action": "Pothole Patching",
        "proposed_maintenance_deadline": "2026-12-20",
        "maintenance_remarks": "Cold-mix patching recommended.",
        "recommended_priority": "Moderate",
        "priority_justification": "Moderate traffic wear needing scheduled patching.",
    }
    data.update(overrides)
    return data


def test_admin_scheduling_permissions_validation_and_notifications(app, clock, database):
    env = _setup_departments_and_users(app)
    c_a1, _, csrf_a1 = env["admin_a1"]
    c_a2, _, csrf_a2 = env["admin_a2"]
    c_b, _, csrf_b = env["admin_b"]
    c_eng_a1, eng_a1_id, _ = env["eng_a1"]

    future_dl = (clock.moment + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    past_dl = (clock.moment - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")

    # Cross-department engineer assignment must fail
    bad_eng = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "MH-PUN-01",
            "road_name": "Karve Road",
            "location": "Nal Stop",
            "assigned_engineer_id": env["eng_b1_id"],
            "deadline": future_dl,
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert bad_eng.status_code == 400

    # Validation rejections
    assert (
        c_a1.post(
            "/api/admin/inspections/assignments",
            json={"road_id": "", "road_name": "X", "location": "Loc", "assigned_engineer_id": eng_a1_id, "deadline": future_dl},
            headers={"X-CSRF-Token": csrf_a1},
        ).status_code
        == 400
    )
    assert (
        c_a1.post(
            "/api/admin/inspections/assignments",
            json={"road_id": "R1", "road_name": "Road", "location": "Loc", "assigned_engineer_id": eng_a1_id, "deadline": past_dl},
            headers={"X-CSRF-Token": csrf_a1},
        ).status_code
        == 400
    )

    # Secondary Admin (Admin 2, non-primary) MUST be allowed to schedule inspections
    ok_res = c_a2.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "  mh-pun-01  ",
            "road_name": "Karve Road",
            "location": "Nal Stop Junction, Pune",
            "assigned_engineer_id": eng_a1_id,
            "deadline": future_dl,
        },
        headers={"X-CSRF-Token": csrf_a2},
    )
    assert ok_res.status_code == 201
    asgn = ok_res.get_json()["assignment"]
    assert asgn["assignment_id"].startswith("ASGN-26MH-")
    assert asgn["road_id"] == "mh-pun-01"
    assert asgn["normalized_road_id"] == "MH-PUN-01"
    assert asgn["status"] == ASSIGNMENT_STATUS_PENDING
    assert asgn["deadline_status"] == "Upcoming"

    # Cross-department admin cannot view or list Dept A assignment
    assert c_b.get("/api/admin/inspections/assignments").get_json()["assignments"] == []
    assert c_b.get(f"/api/admin/inspections/assignments/{asgn['assignment_id']}").status_code == 403

    # Engineer A1 received persistent notification
    notes = c_eng_a1.get("/api/engineer/notifications").get_json()
    assert notes["unread_count"] == 1
    assert notes["notifications"][0]["notification_type"] == "ASSIGNMENT_CREATED"
    assert notes["notifications"][0]["assignment_id"] == asgn["assignment_id"]

    # History event recorded
    detail = c_a1.get(f"/api/admin/inspections/assignments/{asgn['assignment_id']}").get_json()["assignment"]
    assert detail["activity_history"][0]["action_type"] == "CREATED"


def test_duplicate_active_road_blocking_completion_release_and_concurrency(app, clock):
    env = _setup_departments_and_users(app)
    c_a1, _, csrf_a1 = env["admin_a1"]
    c_a2, _, csrf_a2 = env["admin_a2"]
    c_eng_a1, eng_a1_id, eng_a1_csrf = env["eng_a1"]
    _, eng_a2_id, _ = env["eng_a2"]

    dl = (clock.moment + timedelta(days=5)).strftime("%Y-%m-%dT%H:%M")

    # Concurrent scheduling for the same road succeeds without active_road_key collision
    results = []
    barrier = Barrier(2)

    def _race_worker(client, token):
        barrier.wait(timeout=5)
        res = client.post(
            "/api/admin/inspections/assignments",
            json={
                "road_id": "MH-RACE-77",
                "road_name": "Baner Main Road",
                "location": "Balewadi Phata",
                "assigned_engineer_id": eng_a1_id,
                "deadline": dl,
            },
            headers={"X-CSRF-Token": token},
        )
        results.append(res.status_code)

    t1 = Thread(target=_race_worker, args=(c_a1, csrf_a1))
    t2 = Thread(target=_race_worker, args=(c_a2, csrf_a2))
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)
    assert all(code in {201, 503} for code in results)
    assert results.count(201) >= 1

    # Multiple Pending assignments are allowed for the same Parent Road ID
    first = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "MH-PUN-DUP-09",
            "road_name": "Senapati Bapat Road",
            "location": "Chaturshringi",
            "assigned_engineer_id": eng_a1_id,
            "deadline": dl,
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert first.status_code == 201
    asgn_id = first.get_json()["assignment"]["assignment_id"]

    # Second Pending assignment with same normalized road_id SUCCEEDS
    dup = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "  mh-pun-dup-09 ",
            "road_name": "SB Road",
            "location": "Near Symbiosis",
            "assigned_engineer_id": eng_a2_id,
            "deadline": dl,
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert dup.status_code == 201
    assert dup.get_json()["assignment"]["status"] == ASSIGNMENT_STATUS_PENDING

    # Submit scheduled inspection for first assignment -> completes it & sets active_road_key=NULL
    start_res = c_eng_a1.post(
        f"/api/engineer/inspections/assignments/{asgn_id}/start",
        headers={"X-CSRF-Token": eng_a1_csrf},
    )
    assert start_res.status_code == 200

    draft_res = c_eng_a1.post(
        "/api/engineer/inspections/draft",
        json={"assignment_id": asgn_id, **_complete_report_payload()},
        headers={"X-CSRF-Token": eng_a1_csrf},
    )
    assert draft_res.status_code == 200
    insp_id = draft_res.get_json()["inspection"]["inspection_id"]

    for idx in range(5):
        c_eng_a1.post(
            f"/api/engineer/inspections/{insp_id}/photos",
            data={"photographs": (_make_img(), f"p{idx}.jpg")},
            content_type="multipart/form-data",
            headers={"X-CSRF-Token": eng_a1_csrf},
        )

    sub_res = c_eng_a1.post(
        f"/api/engineer/inspections/{insp_id}/submit",
        json={"assignment_id": asgn_id, **_complete_report_payload()},
        headers={"X-CSRF-Token": eng_a1_csrf},
    )
    assert sub_res.status_code == 200

    # Admin & Engineer detail endpoints include linked assignment metadata for scheduled inspection
    adm_detail = c_a1.get(f"/api/admin/inspections/{insp_id}")
    assert adm_detail.status_code == 200
    adm_insp = adm_detail.get_json()["inspection"]
    assert adm_insp["assignment"]["assignment_id"] == asgn_id
    assert adm_insp["assignment"]["status"] == ASSIGNMENT_STATUS_COMPLETED
    assert adm_insp["assignment"]["deadline_status"] in {"On Time", "Missed"}

    eng_detail = c_eng_a1.get(f"/api/engineer/inspections/{insp_id}")
    assert eng_detail.status_code == 200
    assert eng_detail.get_json()["inspection"]["assignment"]["assignment_id"] == asgn_id

    # Now a NEW scheduled assignment for the same road succeeds cleanly
    re_sched = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "MH-PUN-DUP-09",
            "road_name": "Senapati Bapat Road",
            "location": "Follow-up Stretch",
            "assigned_engineer_id": eng_a2_id,
            "deadline": dl,
        },
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert re_sched.status_code == 201


def test_complete_scheduled_and_independent_lifecycle_reassignment_and_deadlines(app, clock, database):
    env = _setup_departments_and_users(app)
    c_a1, _, csrf_a1 = env["admin_a1"]
    c_a2, _, _ = env["admin_a2"]
    c_eng_a1, eng_a1_id, eng_a1_csrf = env["eng_a1"]
    c_eng_a2, eng_a2_id, eng_a2_csrf = env["eng_a2"]

    dl_early = (clock.moment + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
    dl_late = (clock.moment + timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M")

    # Schedule two assignments to Eng A1
    a_late = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "MH-PUN-200",
            "road_name": "Paud Road",
            "location": "Kothrud",
            "assigned_engineer_id": eng_a1_id,
            "deadline": dl_late,
        },
        headers={"X-CSRF-Token": csrf_a1},
    ).get_json()["assignment"]["assignment_id"]

    a_early = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "MH-PUN-100",
            "road_name": "JM Road",
            "location": "Deccan Gymkhana",
            "assigned_engineer_id": eng_a1_id,
            "deadline": dl_early,
        },
        headers={"X-CSRF-Token": csrf_a1},
    ).get_json()["assignment"]["assignment_id"]

    # Sorted earliest deadline first for Eng A1
    a1_list = c_eng_a1.get("/api/engineer/inspections/assignments").get_json()["assignments"]
    assert [a["assignment_id"] for a in a1_list] == [a_early, a_late]

    # Eng A2 cannot view or edit Eng A1's assignment
    assert c_eng_a2.get(f"/api/engineer/inspections/assignments/{a_early}").status_code == 403

    # Independent inspection for MH-PUN-100 shows active warning, succeeds, and MUST NOT complete assignment a_early
    warn_res = c_eng_a2.get("/api/engineer/inspections/road-status?road_id=mh-pun-100").get_json()
    assert warn_res["active_assignment_exists"] is True
    assert "active scheduled inspection already exists" in warn_res["warning"]

    ind_draft = c_eng_a2.post(
        "/api/engineer/inspections/draft",
        json=_complete_report_payload(road_id="MH-PUN-100", road_location="Deccan"),
        headers={"X-CSRF-Token": eng_a2_csrf},
    )
    assert ind_draft.status_code == 200
    assert "active scheduled inspection already exists" in ind_draft.get_json()["inspection"]["active_assignment_warning"]
    ind_id = ind_draft.get_json()["inspection"]["inspection_id"]
    for idx in range(5):
        c_eng_a2.post(
            f"/api/engineer/inspections/{ind_id}/photos",
            data={"photographs": (_make_img(), f"ind{idx}.jpg")},
            content_type="multipart/form-data",
            headers={"X-CSRF-Token": eng_a2_csrf},
        )
    assert c_eng_a2.post(
        f"/api/engineer/inspections/{ind_id}/submit",
        json=_complete_report_payload(road_id="MH-PUN-100", road_location="Deccan"),
        headers={"X-CSRF-Token": eng_a2_csrf},
    ).status_code == 200

    # Assignment a_early MUST still be Pending!
    assert (
        c_a1.get(f"/api/admin/inspections/assignments/{a_early}").get_json()["assignment"]["status"]
        == ASSIGNMENT_STATUS_PENDING
    )

    # Admin reassigns a_early from Eng A1 to Eng A2 -> both receive notifications & lists update
    re_res = c_a1.patch(
        f"/api/admin/inspections/assignments/{a_early}",
        json={"assigned_engineer_id": eng_a2_id},
        headers={"X-CSRF-Token": csrf_a1},
    )
    assert re_res.status_code == 200
    assert [a["assignment_id"] for a in c_eng_a1.get("/api/engineer/inspections/assignments").get_json()["assignments"]] == [a_late]
    assert [a["assignment_id"] for a in c_eng_a2.get("/api/engineer/inspections/assignments").get_json()["assignments"]] == [a_early]

    notes_a1 = c_eng_a1.get("/api/engineer/notifications").get_json()["notifications"]
    notes_a2 = c_eng_a2.get("/api/engineer/notifications").get_json()["notifications"]
    assert any(n["notification_type"] == "ASSIGNMENT_UNASSIGNED" for n in notes_a1)
    assert any(n["notification_type"] == "ASSIGNMENT_REASSIGNED" for n in notes_a2)

    # Eng A2 starts assignment & saves draft -> MUST remain Pending
    assert c_eng_a2.post(
        f"/api/engineer/inspections/assignments/{a_early}/start",
        headers={"X-CSRF-Token": eng_a2_csrf},
    ).status_code == 200
    sched_draft = c_eng_a2.post(
        "/api/engineer/inspections/draft",
        json={"assignment_id": a_early, "road_id": "TAMPERED", "is_damage_present": False},
        headers={"X-CSRF-Token": eng_a2_csrf},
    ).get_json()["inspection"]
    assert sched_draft["road_id"] == "MH-PUN-100"  # Locked to assignment's road_id
    sched_insp_id = sched_draft["inspection_id"]

    # Failed submission (<5 photos) does NOT complete assignment
    assert c_eng_a2.post(
        f"/api/engineer/inspections/{sched_insp_id}/submit",
        json=_complete_report_payload(),
        headers={"X-CSRF-Token": eng_a2_csrf},
    ).status_code == 400
    assert c_eng_a2.get(f"/api/engineer/inspections/assignments/{a_early}").get_json()["assignment"]["status"] == ASSIGNMENT_STATUS_PENDING

    # Upload 5 photos & submit EXACTLY at dl_early -> On Time!
    for idx in range(5):
        c_eng_a2.post(
            f"/api/engineer/inspections/{sched_insp_id}/photos",
            data={"photographs": (_make_img(), f"s{idx}.jpg")},
            content_type="multipart/form-data",
            headers={"X-CSRF-Token": eng_a2_csrf},
        )
    clock.moment = datetime.fromisoformat(dl_early).replace(tzinfo=IST)
    ok_sub = c_eng_a2.post(
        f"/api/engineer/inspections/{sched_insp_id}/submit",
        json=_complete_report_payload(proposed_maintenance_deadline="2026-12-22"),
        headers={"X-CSRF-Token": eng_a2_csrf},
    )
    assert ok_sub.status_code == 200
    assert ok_sub.get_json()["inspection"]["completed_assignment"]["status"] == ASSIGNMENT_STATUS_COMPLETED
    assert ok_sub.get_json()["inspection"]["completed_assignment"]["deadline_status"] == "On Time"

    # Both Admin 1 and Admin 2 received completion notification
    a1_admin_notes = c_a1.get("/api/admin/notifications").get_json()
    a2_admin_notes = c_a2.get("/api/admin/notifications").get_json()
    assert a1_admin_notes["unread_count"] == 1
    assert a2_admin_notes["unread_count"] == 1
    assert a1_admin_notes["notifications"][0]["notification_type"] == "ASSIGNMENT_COMPLETED"

    # Missed deadline check on Pending a_late: advance clock past dl_late
    clock.moment = datetime.fromisoformat(dl_late).replace(tzinfo=IST) + timedelta(minutes=5)
    late_detail = c_eng_a1.get(f"/api/engineer/inspections/assignments/{a_late}").get_json()["assignment"]
    assert late_detail["status"] == ASSIGNMENT_STATUS_PENDING
    assert late_detail["deadline_status"] == "Missed"

    # Complete a_late past deadline -> status=Completed, deadline_status=Missed
    late_draft = c_eng_a1.post(
        "/api/engineer/inspections/draft",
        json={"assignment_id": a_late},
        headers={"X-CSRF-Token": eng_a1_csrf},
    ).get_json()["inspection"]["inspection_id"]
    for idx in range(5):
        c_eng_a1.post(
            f"/api/engineer/inspections/{late_draft}/photos",
            data={"photographs": (_make_img(), f"l{idx}.jpg")},
            content_type="multipart/form-data",
            headers={"X-CSRF-Token": eng_a1_csrf},
        )
    late_sub = c_eng_a1.post(
        f"/api/engineer/inspections/{late_draft}/submit",
        json=_complete_report_payload(proposed_maintenance_deadline="2026-12-25"),
        headers={"X-CSRF-Token": eng_a1_csrf},
    )
    assert late_sub.status_code == 200
    assert late_sub.get_json()["inspection"]["completed_assignment"]["deadline_status"] == "Missed"

    # Notification mark-read / read-all / cross-engineer isolation
    note_id_a2 = notes_a2[0]["notification_id"]
    assert c_eng_a1.patch(
        f"/api/engineer/notifications/{note_id_a2}/read",
        headers={"X-CSRF-Token": eng_a1_csrf},
    ).status_code == 404
    assert c_eng_a2.patch(
        f"/api/engineer/notifications/{note_id_a2}/read",
        headers={"X-CSRF-Token": eng_a2_csrf},
    ).status_code == 200
    assert c_eng_a1.patch(
        "/api/engineer/notifications/read-all",
        headers={"X-CSRF-Token": eng_a1_csrf},
    ).status_code == 200
    assert c_eng_a1.get("/api/engineer/notifications").get_json()["unread_count"] == 0


def test_road_lookup_adapter_and_engineer_assignment_edits(app, clock):
    env = _setup_departments_and_users(app)
    c_a1, _, csrf_a1 = env["admin_a1"]
    c_eng_a1, eng_a1_id, eng_a1_csrf = env["eng_a1"]

    # Unconfigured GIS adapter returns manual fallback cleanly without fake data
    lk = c_a1.get("/api/admin/roads/lookup?road_id=MH-PUN-999").get_json()
    assert lk["available"] is False
    assert lk["found"] is False
    assert lk["location"] == ""
    assert lk["source"] == "manual"

    dl = (clock.moment + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    asgn_id = c_a1.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "MH-PUN-301",
            "road_name": "Law College Road",
            "location": "FTII Gate",
            "assigned_engineer_id": eng_a1_id,
            "deadline": dl,
        },
        headers={"X-CSRF-Token": csrf_a1},
    ).get_json()["assignment"]["assignment_id"]

    # Assigned engineer edits permitted location & deadline cleanly
    new_dl = (clock.moment + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    upd = c_eng_a1.patch(
        f"/api/engineer/inspections/assignments/{asgn_id}",
        json={"location": "FTII Main Gate to Nal Stop", "deadline": new_dl},
        headers={"X-CSRF-Token": eng_a1_csrf},
    )
    assert upd.status_code == 200
    updated = upd.get_json()["assignment"]
    assert updated["location"] == "FTII Main Gate to Nal Stop"
    assert len(updated["activity_history"]) == 2


def test_admin_assignment_rejects_unmatched_manual_pin_and_persists_verified_matched_segment(
    app, clock, database
):
    from app.models.gis import RoadCorridor, RoadSegment

    env = _setup_departments_and_users(app)
    client, _admin_id, csrf = env["admin_a1"]
    _client, engineer_id, _csrf = env["eng_a1"]

    region_wkt = "POLYGON((73.7 18.4, 74.0 18.4, 74.0 18.6, 73.7 18.6, 73.7 18.4))"
    outside_wkt = "POLYGON((74.1 18.4, 74.3 18.4, 74.3 18.6, 74.1 18.6, 74.1 18.4))"
    with database.session() as session, session.begin():
        session.add_all([
            AdminRegion(
                region_id="phase3a-authorized-pmc",
                name="Pune Municipal Corporation",
                name_key="punemunicipalcorporation",
                region_type="municipality",
                lgd_code="251530",
                geometry=region_wkt,
                min_lon=73.7,
                min_lat=18.4,
                max_lon=74.0,
                max_lat=18.6,
                verification_status="verified",
                activation_status="active",
            ),
            AdminRegion(
                region_id="phase3a-outside-region",
                name="Outside Region",
                name_key="outsideregion",
                region_type="municipality",
                lgd_code="999999",
                geometry=outside_wkt,
                min_lon=74.1,
                min_lat=18.4,
                max_lon=74.3,
                max_lat=18.6,
                verification_status="verified",
                activation_status="active",
            ),
            RoadCorridor(
                road_id="corridor-pmc-verified-1",
                road_code="SRAMS-OSM-2001",
                road_name="Fergusson College Road",
                region_id="phase3a-authorized-pmc",
                municipality_region_id="phase3a-authorized-pmc",
                source_system="osm",
                external_road_id="2001",
                road_type="primary",
                active=True,
            ),
            RoadSegment(
                segment_id="seg-pmc-verified-1",
                road_id="corridor-pmc-verified-1",
                segment_key="seg-pmc-verified-1",
                osm_way_ids="[]",
                primary_osm_way_id=2001,
                road_name="Fergusson College Road",
                highway="primary",
                network_layer="motorable",
                geometry="LINESTRING(73.8495 18.5200, 73.8505 18.5200)",
                min_lon=73.8495,
                min_lat=18.5200,
                max_lon=73.8505,
                max_lat=18.5200,
                segment_length_m=100.0,
                municipality_region_id="phase3a-authorized-pmc",
                active=True,
            ),
            RoadSegment(
                segment_id="seg-outside-1",
                segment_key="seg-outside-1",
                osm_way_ids="[]",
                primary_osm_way_id=2001,
                road_name="Outside Highway",
                highway="primary",
                network_layer="motorable",
                geometry="LINESTRING(74.15 18.5200, 74.16 18.5200)",
                min_lon=74.15,
                min_lat=18.5200,
                max_lon=74.16,
                max_lat=18.5200,
                segment_length_m=100.0,
                municipality_region_id="phase3a-outside-region",
                active=True,
            ),
        ])

    deadline = (clock.moment + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")

    # 1. Forged unmatched/manual-pin payload is rejected
    unmatched_resp = client.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": None,
            "road_name": "Unmatched map pin",
            "location": "Confirmed field location",
            "assigned_engineer_id": engineer_id,
            "deadline": deadline,
            "road_segment_id": None,
            "latitude": 18.52,
            "longitude": 73.85,
            "location_match_status": "unmatched",
            "location_source": "manual_pin",
            "manual_pin_confirmed": True,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert unmatched_resp.status_code == 400

    # 2. Forged road_id or out-of-scope segment is rejected
    forged_road_resp = client.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "FORGED-ROAD-ID",
            "road_name": "Fergusson College Road",
            "location": "Pune Municipal Corporation · 18.520000, 73.850000",
            "assigned_engineer_id": engineer_id,
            "deadline": deadline,
            "road_segment_id": "seg-pmc-verified-1",
            "latitude": 18.52,
            "longitude": 73.85,
            "location_match_status": "matched",
            "location_source": "map_pin",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert forged_road_resp.status_code == 400

    out_of_scope_resp = client.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": None,
            "road_name": "Outside Highway",
            "location": "Outside · 18.520000, 74.155000",
            "assigned_engineer_id": engineer_id,
            "deadline": deadline,
            "road_segment_id": "seg-outside-1",
            "latitude": 18.52,
            "longitude": 74.155,
            "location_match_status": "matched",
            "location_source": "map_pin",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert out_of_scope_resp.status_code == 400

    # 3. Valid matched segment revalidates server-side & persists verified parent road_id
    response = client.post(
        "/api/admin/inspections/assignments",
        json={
            "road_id": "corridor-pmc-verified-1",
            "road_name": "Client Spoofed Name",
            "location": "Pune Municipal Corporation · 18.520000, 73.850000",
            "assigned_engineer_id": engineer_id,
            "deadline": deadline,
            "road_segment_id": "seg-pmc-verified-1",
            "latitude": 18.52,
            "longitude": 73.85,
            "location_match_status": "matched",
            "location_source": "map_pin",
            "admin_region_id": "forged-region",
            "match_distance_m": 999.0,
        },
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 201, response.get_json()
    payload = response.get_json()["assignment"]
    assert payload["road_id"] == "corridor-pmc-verified-1"
    assert payload["road_segment_id"] == "seg-pmc-verified-1"
    assert payload["road_name"] == "Fergusson College Road"
    assert payload["location_match_status"] == "matched"
    assert payload["location_source"] == "map_pin"
    assert payload["admin_region_id"] == "phase3a-authorized-pmc"
    assert payload["admin_region_name"] == "Pune Municipal Corporation"
    assert payload["match_distance_m"] == 0.0

    with database.session() as session:
        persisted = session.execute(
            select(InspectionAssignment).where(
                InspectionAssignment.assignment_id == payload["assignment_id"]
            )
        ).scalar_one()
        assert persisted.road_id == "corridor-pmc-verified-1"
        assert persisted.road_segment_id == "seg-pmc-verified-1"
        assert persisted.road_name == "Fergusson College Road"
        assert persisted.admin_region_id == "phase3a-authorized-pmc"
        assert persisted.location_match_status == "matched"
        assert persisted.location_source == "map_pin"
        assert persisted.match_distance_m == 0.0
