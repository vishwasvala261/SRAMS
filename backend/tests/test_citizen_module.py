"""End-to-end tests for the SRAMS Citizen Database Module."""

from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.models import (
    Citizen,
    CitizenNotification,
    CitizenReportAttachment,
    CitizenReportStatusHistory,
)
from app.models.gis import AdminRegion, CitizenReport, RoadCorridor, RoadSegment


def _png_bytes(color=(20, 80, 140)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 64), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _register_citizen(client, email="citizen1@example.com", password="Password123!"):
    return client.post(
        "/api/citizen/auth/register",
        json={
            "full_name": "Asha Patil",
            "email": email,
            "mobile_number": "+91 9876543210",
            "password": password,
        },
    )


def test_citizen_registration_login_hash_and_disabled_account(client, database):
    # 1. Registration works
    res = _register_citizen(client, email="asha@example.com", password="SecretPass123!")
    assert res.status_code == 201, res.get_json()
    data = res.get_json()
    assert data["authenticated"] is True
    citizen_id = data["citizen"]["citizen_id"]
    csrf = data["csrf_token"]

    # 2. Duplicate email prevented
    dup = _register_citizen(client, email="asha@example.com", password="SecretPass123!")
    assert dup.status_code == 409

    # 3. Password stored as secure scrypt hash
    with database.session() as session:
        row = session.get(Citizen, citizen_id)
        assert row is not None
        assert row.password_hash != "SecretPass123!"
        assert row.password_hash.startswith("scrypt:")

    # Logout
    assert client.post("/api/citizen/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200

    # 4. Incorrect password rejected
    bad_login = client.post(
        "/api/citizen/auth/login",
        json={"email": "asha@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # 5. Correct password login works
    good_login = client.post(
        "/api/citizen/auth/login",
        json={"email": "asha@example.com", "password": "SecretPass123!"},
    )
    assert good_login.status_code == 200
    csrf2 = good_login.get_json()["csrf_token"]

    # Profile & password update
    prof = client.put(
        "/api/citizen/profile",
        json={"full_name": "Asha R. Patil", "mobile_number": "9876500000"},
        headers={"X-CSRF-Token": csrf2},
    )
    assert prof.status_code == 200
    assert prof.get_json()["citizen"]["full_name"] == "Asha R. Patil"

    pw_upd = client.put(
        "/api/citizen/profile/password",
        json={"current_password": "SecretPass123!", "new_password": "NewSecretPass123!"},
        headers={"X-CSRF-Token": csrf2},
    )
    assert pw_upd.status_code == 200

    # 6. Disabled accounts cannot log in
    dis = client.patch(
        "/api/citizen/profile/status",
        json={"account_status": "DISABLED"},
        headers={"X-CSRF-Token": csrf2},
    )
    assert dis.status_code == 200
    assert dis.get_json()["citizen"]["account_status"] == "DISABLED"

    disabled_login = client.post(
        "/api/citizen/auth/login",
        json={"email": "asha@example.com", "password": "NewSecretPass123!"},
    )
    assert disabled_login.status_code == 403


def test_citizen_complaint_gis_match_attachments_history_notifications_and_isolation(app, database):
    # Seed GIS road corridor and segment
    with database.session() as session, session.begin():
        region_id = "region-cit-test"
        corridor_id = "COR-CIT-1"
        segment_id = "SEG-CIT-1"
        session.add(
            AdminRegion(
                region_id=region_id,
                name="Pune Municipal Corporation",
                name_key="punemunicipalcorporation",
                region_type="municipality",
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
                road_name="FC Road",
            )
        )
        session.add(
            RoadSegment(
                segment_id=segment_id,
                segment_key="seg-cit-1-key",
                osm_way_ids="7001",
                primary_osm_way_id=7001,
                highway="primary",
                road_id=corridor_id,
                road_name="FC Road",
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

    c1 = app.test_client()
    c2 = app.test_client()

    r1 = _register_citizen(c1, email="cit1@example.com")
    assert r1.status_code == 201
    csrf1 = r1.get_json()["csrf_token"]
    cit1_id = r1.get_json()["citizen"]["citizen_id"]

    r2 = _register_citizen(c2, email="cit2@example.com")
    assert r2.status_code == 201
    csrf2 = r2.get_json()["csrf_token"]

    # Submit complaint with 2 photographs (multipart)
    sub = c1.post(
        "/api/citizen/complaints",
        data={
            "title": "Deep pothole on FC Road",
            "category": "pothole",
            "description": "Large pothole near bus stop causing traffic slowdown.",
            "latitude": "18.5200",
            "longitude": "73.8500",
            "photographs": [
                (BytesIO(_png_bytes((10, 20, 30))), "pothole1.png"),
                (BytesIO(_png_bytes((40, 50, 60))), "pothole2.png"),
            ],
        },
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf1},
    )
    assert sub.status_code == 201, sub.get_json()
    comp = sub.get_json()["complaint"]
    report_id = comp["report_id"]

    # GIS road matching reused existing segment_id and road_id
    assert comp["segment_id"] == segment_id
    assert comp["road_id"] == corridor_id
    assert comp["matching_status"] == "matched"
    assert comp["attachment_count"] == 2
    assert len(comp["attachments"]) == 2
    assert len(comp["status_history"]) == 1
    assert comp["status_history"][0]["new_status"] == "SUBMITTED"

    # Upload a 3rd attachment
    att_res = c1.post(
        f"/api/citizen/complaints/{report_id}/attachments",
        data={"attachments": (BytesIO(_png_bytes((70, 80, 90))), "pothole3.png")},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf1},
    )
    assert att_res.status_code == 200
    assert att_res.get_json()["complaint"]["attachment_count"] == 3

    # Serve attachment works for owner
    att_id = att_res.get_json()["complaint"]["attachments"][0]["attachment_id"]
    assert c1.get(f"/api/citizen/complaints/{report_id}/attachments/{att_id}").status_code == 200

    # Comment works
    comm = c1.post(
        f"/api/citizen/complaints/{report_id}/comments",
        json={"message": "Please inspect before evening peak hours."},
        headers={"X-CSRF-Token": csrf1},
    )
    assert comm.status_code == 201

    # Citizen 2 cannot access Citizen 1's complaint or attachments
    assert c2.get(f"/api/citizen/complaints/{report_id}").status_code == 403
    assert c2.get(f"/api/citizen/complaints/{report_id}/attachments/{att_id}").status_code == 403
    assert c2.get("/api/citizen/complaints").get_json()["complaints"] == []

    # Staff status transition creates history + notification for Citizen 1
    app.extensions["srams"]["citizen_complaints"].update_complaint_status_by_staff(
        report_id=report_id,
        new_status="UNDER_REVIEW",
        actor_type="ADMIN",
        actor_id="ADM-TEST1",
        remarks="Queued for field verification.",
    )

    notes_res = c1.get("/api/citizen/notifications")
    assert notes_res.status_code == 200
    notes = notes_res.get_json()["notifications"]
    assert len(notes) == 2
    assert notes_res.get_json()["unread_count"] == 2

    # Mark first notification read
    n_id = notes[0]["notification_id"]
    assert (
        c1.post(f"/api/citizen/notifications/{n_id}/read", headers={"X-CSRF-Token": csrf1}).status_code
        == 200
    )
    assert c1.get("/api/citizen/notifications").get_json()["unread_count"] == 1
    assert c2.get("/api/citizen/notifications").get_json()["notifications"] == []

    # Verify DB rows
    with database.session() as session:
        assert session.get(CitizenReport, report_id).citizen_id == cit1_id
        assert len(
            session.execute(
                select(CitizenReportAttachment).where(CitizenReportAttachment.report_id == report_id)
            ).all()
        ) == 3
        assert len(
            session.execute(
                select(CitizenReportStatusHistory).where(
                    CitizenReportStatusHistory.report_id == report_id
                )
            ).all()
        ) == 2
        assert len(
            session.execute(
                select(CitizenNotification).where(CitizenNotification.citizen_id == cit1_id)
            ).all()
        ) == 2
