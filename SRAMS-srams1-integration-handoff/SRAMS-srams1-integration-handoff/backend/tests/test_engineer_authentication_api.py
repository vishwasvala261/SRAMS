"""
End-to-end tests for Civil Engineer Login, Server-Side Sessions, Protected Details, and Logout.
Uses real Civil Engineer accounts created via Primary Administrator POST /api/admin/engineers.
"""

from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app import create_app
from app.config import Config
from app.models import Department, Engineer, EngineerSession
from tests.conftest import FakeDirectory, make_payload

REGISTER_URL = "/api/departments/register"
ADMIN_LOGIN_URL = "/api/auth/login"
ADMIN_ME_URL = "/api/auth/me"
ADMIN_PORTAL_URL = "/api/admin/portal"
CREATE_ENGINEER_URL = "/api/admin/engineers"

ENG_LOGIN_URL = "/api/engineer/auth/login"
ENG_ME_URL = "/api/engineer/auth/me"
ENG_LOGOUT_URL = "/api/engineer/auth/logout"
ENG_DETAILS_URL = "/api/engineer/details"

DEPT_A_PASS = "PuneCivic@2026!"
DEPT_B_PASS = "GujaratCivic@2026!"


def create_department_and_engineer(
    app,
    dept_overrides=None,
    eng_overrides=None,
):
    dept_overrides = dept_overrides or {}
    eng_overrides = eng_overrides or {}

    client = app.test_client()
    dept_params = {"password": DEPT_A_PASS, "confirm_password": DEPT_A_PASS}
    dept_params.update(dept_overrides)
    reg_res = client.post(REGISTER_URL, json=make_payload(**dept_params))
    assert reg_res.status_code == 201, reg_res.get_data(as_text=True)
    reg = reg_res.get_json()

    dept_id = reg["department"]["department_id"]
    primary_admin_id = reg["administrators"][0]["administration_id"]
    dept_password = dept_params["password"]

    login_res = client.post(
        ADMIN_LOGIN_URL,
        json={
            "department_id": dept_id,
            "administration_id": primary_admin_id,
            "password": dept_password,
        },
    )
    assert login_res.status_code == 200
    csrf = login_res.get_json()["csrf_token"]

    eng_payload = {
        "full_name": "Meera Kulkarni",
        "date_of_birth": "1994-08-15",
        "mobile_number": "9876543210",
        "email": f"meera.{dept_id.lower()}@example.in",
        "qualification": "B.Tech in Civil Engineering",
        "joining_date": "2026-11-27",
    }
    eng_payload.update(eng_overrides)

    eng_res = client.post(
        CREATE_ENGINEER_URL,
        json=eng_payload,
        headers={"X-CSRF-Token": csrf},
    )
    assert eng_res.status_code == 201, eng_res.get_data(as_text=True)
    created = eng_res.get_json()
    return {
        "department": reg["department"],
        "admin_id": primary_admin_id,
        "dept_password": dept_password,
        "engineer": created["engineer"],
        "engineer_id": created["credentials"]["engineer_id"],
        "password": created["credentials"]["temporary_password"],
    }


# ------------------------------------ 1. Valid 3-credential login & details contract
def test_engineer_valid_three_credential_login_and_details(app, database):
    data = create_department_and_engineer(
        app,
        dept_overrides={
            "state_id": "24",
            "district_id": "446",
            "governing_body_id": "300446",
            "department_name": "Gandhinagar Road Assets Department",
            "official_email": "roads@gandhinagar-auth.example.in",
        },
        eng_overrides={
            "full_name": "Neha Desai",
            "email": "neha.desai@gandhinagar.example.in",
            "qualification": "Other (Specify)",
            "other_qualification": "M.Tech in Structural Engineering",
        },
    )

    eng_client = app.test_client()
    res = eng_client.post(
        ENG_LOGIN_URL,
        json={
            "department_id": data["department"]["department_id"].lower(),
            "engineer_id": f"  {data['engineer_id'].lower()}  ",
            "password": data["password"],
        },
    )
    body = res.get_json()
    raw = res.get_data(as_text=True)
    set_cookie = res.headers.get("Set-Cookie", "")

    assert res.status_code == 200
    assert body["success"] is True and body["authenticated"] is True
    assert "HttpOnly" in set_cookie and "SameSite=Lax" in set_cookie
    assert data["password"] not in raw
    assert "password_hash" not in raw and "scrypt:" not in raw
    assert body["csrf_token"] and len(body["csrf_token"]) >= 32

    # Server-side EngineerSession stored hashed
    with database.session() as s:
        sess_row = s.scalars(select(EngineerSession)).one()
        assert len(sess_row.session_token_hash) == 64
        assert sess_row.department_id == data["department"]["department_id"]
        assert sess_row.engineer_id == data["engineer_id"]
        assert sess_row.revoked_at is None

    # Fetch protected Engineer Details endpoint
    details_res = eng_client.get(ENG_DETAILS_URL)
    details_body = details_res.get_json()
    details_raw = details_res.get_data(as_text=True)
    assert details_res.status_code == 200
    assert details_body["authenticated"] is True
    eng = details_body["engineer"]
    assert eng == {
        "full_name": "Neha Desai",
        "engineer_id": "26GJCER001GN2711",
        "date_of_birth": "1994-08-15",
        "mobile_number": "9876543210",
        "email": "neha.desai@gandhinagar.example.in",
        "department_name": "Gandhinagar Road Assets Department",
        "department_id": data["department"]["department_id"],
        "state": "Gujarat",
        "district": "Gandhinagar",
        "designation": "Civil Engineer",
        "qualification": "M.Tech in Structural Engineering",
        "joining_date": "2026-11-27",
    }
    assert "password_hash" not in details_raw and data["password"] not in details_raw


# ---------- 2, 3, 4, 5. Invalid credentials & cross-account combination rejection
def test_three_credential_mismatch_and_cross_account_combinations_rejected_uniformly(app):
    dept_a = create_department_and_engineer(app)
    dept_b = create_department_and_engineer(
        app,
        dept_overrides={
            "state_id": "24",
            "district_id": "459",
            "governing_body_id": "300459",
            "department_name": "Surat Road Division",
            "official_email": "roads@surat-auth.example.in",
            "password": DEPT_B_PASS,
            "confirm_password": DEPT_B_PASS,
        },
        eng_overrides={
            "full_name": "Rohan Shah",
            "email": "rohan.shah@surat.example.in",
        },
    )

    # Also create a second engineer in Dept A to test same-department cross-password rejection
    c_admin_a = app.test_client()
    login_a = c_admin_a.post(
        ADMIN_LOGIN_URL,
        json={
            "department_id": dept_a["department"]["department_id"],
            "administration_id": dept_a["admin_id"],
            "password": dept_a["dept_password"],
        },
    )
    csrf_a = login_a.get_json()["csrf_token"]
    eng_a2_res = c_admin_a.post(
        CREATE_ENGINEER_URL,
        json={
            "full_name": "Vikram Joshi",
            "date_of_birth": "1993-02-10",
            "mobile_number": "9876543299",
            "email": "vikram.joshi@pune.example.in",
            "qualification": "B.E. in Civil Engineering",
            "joining_date": "2026-12-01",
        },
        headers={"X-CSRF-Token": csrf_a},
    ).get_json()
    eng_a2_id = eng_a2_res["credentials"]["engineer_id"]
    eng_a2_pw = eng_a2_res["credentials"]["temporary_password"]

    cases = [
        # Correct Dept A + wrong Engineer ID + correct password A
        {
            "department_id": dept_a["department"]["department_id"],
            "engineer_id": "26MHCER999PN2711",
            "password": dept_a["password"],
        },
        # Wrong Dept ID + correct Engineer ID A + correct password A
        {
            "department_id": "MHPN999999",
            "engineer_id": dept_a["engineer_id"],
            "password": dept_a["password"],
        },
        # Correct Dept A + correct Engineer ID A + wrong password
        {
            "department_id": dept_a["department"]["department_id"],
            "engineer_id": dept_a["engineer_id"],
            "password": "WrongPassword!99",
        },
        # Cross-department combination: Dept A + Engineer B + Password B
        {
            "department_id": dept_a["department"]["department_id"],
            "engineer_id": dept_b["engineer_id"],
            "password": dept_b["password"],
        },
        # Cross-department combination: Dept B + Engineer A + Password A
        {
            "department_id": dept_b["department"]["department_id"],
            "engineer_id": dept_a["engineer_id"],
            "password": dept_a["password"],
        },
        # Same-department cross-engineer combination: Dept A + Engineer A1 + Password A2
        {
            "department_id": dept_a["department"]["department_id"],
            "engineer_id": dept_a["engineer_id"],
            "password": eng_a2_pw,
        },
        # Same-department cross-engineer combination: Dept A + Engineer A2 + Password A1
        {
            "department_id": dept_a["department"]["department_id"],
            "engineer_id": eng_a2_id,
            "password": dept_a["password"],
        },
    ]

    messages = set()
    client = app.test_client()
    for payload in cases:
        res = client.post(ENG_LOGIN_URL, json=payload)
        body = res.get_json()
        assert res.status_code == 401, payload
        assert body["authenticated"] is False
        assert body["error"]["code"] == "INVALID_CREDENTIALS"
        messages.add(body["error"]["message"])

    assert messages == {"Invalid Department ID, Engineer ID, or Password."}
    assert client.get(ENG_ME_URL).status_code == 401
    assert client.get(ENG_DETAILS_URL).status_code == 401


@pytest.mark.parametrize(
    "payload,expected_field",
    [
        ({"department_id": "", "engineer_id": "26MHCER001PN2711", "password": "secret"}, "department_id"),
        ({"department_id": "MHPN071201", "engineer_id": "", "password": "secret"}, "engineer_id"),
        ({"department_id": "MHPN071201", "engineer_id": "26MHCER001PN2711", "password": ""}, "password"),
        ({"department_id": "bad;drop", "engineer_id": "26MHCER001PN2711", "password": "secret"}, "department_id"),
    ],
)
def test_missing_or_malformed_engineer_login_returns_400(app, payload, expected_field):
    client = app.test_client()
    res = client.post(ENG_LOGIN_URL, json=payload)
    assert res.status_code == 400
    assert expected_field in res.get_json()["error"]["fields"]


# --------------- 6, 7, 8, 9, 10. Session persistence, isolation, expiry & logout
def test_engineer_session_persistence_refresh_isolation_and_logout(app):
    unauth = app.test_client()
    assert unauth.get(ENG_ME_URL).status_code == 401
    assert unauth.get(ENG_DETAILS_URL).status_code == 401

    eng_a = create_department_and_engineer(app)
    eng_b = create_department_and_engineer(
        app,
        dept_overrides={
            "state_id": "9",
            "district_id": "600",
            "governing_body_id": "300600",
            "department_name": "Lucknow Road Division",
            "official_email": "roads@lucknow-eng.example.in",
            "password": DEPT_B_PASS,
            "confirm_password": DEPT_B_PASS,
        },
        eng_overrides={
            "full_name": "Ananya Verma",
            "email": "ananya.verma@lucknow.example.in",
        },
    )

    client_a = app.test_client()
    login_res = client_a.post(
        ENG_LOGIN_URL,
        json={
            "department_id": eng_a["department"]["department_id"],
            "engineer_id": eng_a["engineer_id"],
            "password": eng_a["password"],
        },
    )
    assert login_res.status_code == 200
    csrf_a = login_res.get_json()["csrf_token"]
    cookie_header = login_res.headers.get("Set-Cookie", "").split(";", 1)[0]
    cookie_name, cookie_val = cookie_header.split("=", 1)

    # Refreshing page keeps authenticated session; forged query params cannot view Engineer B
    for _ in range(3):
        me_res = client_a.get(ENG_ME_URL)
        assert me_res.status_code == 200
        assert me_res.get_json()["engineer"]["engineer_id"] == eng_a["engineer_id"]

        details_res = client_a.get(f"{ENG_DETAILS_URL}?engineer_id={eng_b['engineer_id']}")
        assert details_res.status_code == 200
        assert details_res.get_json()["engineer"]["engineer_id"] == eng_a["engineer_id"]
        assert details_res.get_json()["engineer"]["full_name"] == "Meera Kulkarni"

    # Logout enforces CSRF
    assert client_a.post(ENG_LOGOUT_URL).status_code == 403
    assert client_a.get(ENG_DETAILS_URL).status_code == 200

    # Logout WITH valid CSRF invalidates session and blocks subsequent access & cookie replay
    logout_res = client_a.post(ENG_LOGOUT_URL, headers={"X-CSRF-Token": csrf_a})
    assert logout_res.status_code == 200
    assert logout_res.get_json()["authenticated"] is False
    assert client_a.get(ENG_ME_URL).status_code == 401
    assert client_a.get(ENG_DETAILS_URL).status_code == 401

    replay = app.test_client()
    replay.set_cookie(cookie_name, cookie_val, domain="localhost")
    assert replay.get(ENG_ME_URL).status_code == 401
    assert replay.get(ENG_DETAILS_URL).status_code == 401


def test_expired_engineer_session_is_rejected_and_revoked(database, clock):
    cfg = Config(session_ttl_seconds=600)
    app = create_app(config=cfg, database=database, directory_service=FakeDirectory(), clock=clock)
    data = create_department_and_engineer(app)

    client = app.test_client()
    assert (
        client.post(
            ENG_LOGIN_URL,
            json={
                "department_id": data["department"]["department_id"],
                "engineer_id": data["engineer_id"],
                "password": data["password"],
            },
        ).status_code
        == 200
    )
    assert client.get(ENG_DETAILS_URL).status_code == 200

    clock.moment = clock.moment + timedelta(seconds=601)
    expired = client.get(ENG_DETAILS_URL)
    assert expired.status_code == 401
    assert "expired" in expired.get_json()["error"]["message"].lower()


def test_inactive_engineer_blocked_only_with_valid_password(app, database):
    data = create_department_and_engineer(app)
    with database.session() as s:
        s.execute(
            update(Engineer).where(Engineer.engineer_id == data["engineer_id"]).values(status="INACTIVE")
        )
        s.commit()

    c = app.test_client()
    wrong_pw = c.post(
        ENG_LOGIN_URL,
        json={
            "department_id": data["department"]["department_id"],
            "engineer_id": data["engineer_id"],
            "password": "WrongPassword!1",
        },
    )
    assert wrong_pw.status_code == 401

    right_pw = c.post(
        ENG_LOGIN_URL,
        json={
            "department_id": data["department"]["department_id"],
            "engineer_id": data["engineer_id"],
            "password": data["password"],
        },
    )
    assert right_pw.status_code == 403
    assert right_pw.get_json()["error"]["code"] == "ACCOUNT_INACTIVE"


# -------------------- 11. Admin session & Engineer session never interfere
def test_engineer_login_and_logout_do_not_break_admin_session(app):
    data = create_department_and_engineer(app)

    shared_browser = app.test_client()
    admin_login = shared_browser.post(
        ADMIN_LOGIN_URL,
        json={
            "department_id": data["department"]["department_id"],
            "administration_id": data["admin_id"],
            "password": data["dept_password"],
        },
    )
    assert admin_login.status_code == 200

    eng_login = shared_browser.post(
        ENG_LOGIN_URL,
        json={
            "department_id": data["department"]["department_id"],
            "engineer_id": data["engineer_id"],
            "password": data["password"],
        },
    )
    assert eng_login.status_code == 200
    eng_csrf = eng_login.get_json()["csrf_token"]

    # Both Admin and Engineer sessions work independently
    assert shared_browser.get(ADMIN_ME_URL).status_code == 200
    assert shared_browser.get(ADMIN_PORTAL_URL).status_code == 200
    assert shared_browser.get(ENG_ME_URL).status_code == 200
    assert shared_browser.get(ENG_DETAILS_URL).status_code == 200

    # Logging out as Engineer revokes ONLY engineer session; Admin remains signed in
    assert shared_browser.post(ENG_LOGOUT_URL, headers={"X-CSRF-Token": eng_csrf}).status_code == 200
    assert shared_browser.get(ENG_DETAILS_URL).status_code == 401
    assert shared_browser.get(ADMIN_ME_URL).status_code == 200
    assert shared_browser.get(ADMIN_PORTAL_URL).status_code == 200
