"""
End-to-end tests for Level 4 Administration Login, Server-Side Sessions, CSRF & Protected Routes.
Uses real Level 3 registration records created via POST /api/departments/register.
"""

from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app import create_app
from app.config import Config
from app.models import AdminSession, Administrator, Department
from tests.conftest import FakeDirectory, make_payload

REGISTER_URL = "/api/departments/register"
LOGIN_URL = "/api/auth/login"
ME_URL = "/api/auth/me"
LOGOUT_URL = "/api/auth/logout"
PORTAL_URL = "/api/admin/portal"

DEPT_A_PASS = "PuneRoad@2026!"
DEPT_B_PASS = "SuratRoad@2026!"


def register_sample_dept(client, **overrides):
    params = {"password": DEPT_A_PASS, "confirm_password": DEPT_A_PASS}
    params.update(overrides)
    res = client.post(REGISTER_URL, json=make_payload(**params))
    assert res.status_code == 201, res.get_data(as_text=True)
    return res.get_json()


# ------------------------------------------------ 1. Valid login & response contract
def test_valid_login_establishes_httponly_session_and_returns_user(client, database):
    reg = register_sample_dept(client)
    dept_id = reg["department"]["department_id"]
    admin_1 = reg["administrators"][0]["administration_id"]

    res = client.post(
        LOGIN_URL,
        json={
            "department_id": dept_id.lower(),  # case-insensitive normalization check
            "administration_id": f"  {admin_1}  ",
            "password": DEPT_A_PASS,
        },
    )
    body = res.get_json()
    raw_text = res.get_data(as_text=True)
    set_cookie = res.headers.get("Set-Cookie", "")

    assert res.status_code == 200
    assert body["success"] is True and body["authenticated"] is True
    assert body["user"]["department_id"] == dept_id
    assert body["user"]["department_name"] == "Pune Road Infrastructure Department"
    assert body["user"]["administration_id"] == admin_1
    assert body["user"]["role"] == "Primary Admin"
    assert body["csrf_token"] and len(body["csrf_token"]) >= 32

    # Security assertions: HTTP-only SameSite cookie, no password/hash leaked
    assert "HttpOnly" in set_cookie
    assert "SameSite=Lax" in set_cookie
    assert DEPT_A_PASS not in raw_text
    assert "password_hash" not in raw_text and "scrypt:" not in raw_text

    # Server-side session row stored hashed (never raw)
    with database.session() as s:
        sess_row = s.scalars(select(AdminSession)).one()
        assert len(sess_row.session_token_hash) == 64
        assert sess_row.department_id == dept_id
        assert sess_row.administration_id == admin_1
        assert sess_row.revoked_at is None


# ----------------------- 2, 3, 4, 5. Invalid credentials & anti-enumeration uniform error
def test_incorrect_password_invalid_ids_and_cross_department_rejected_uniformly(client):
    dept_a = register_sample_dept(client)
    dept_b = register_sample_dept(
        client,
        state_id="24",
        district_id="459",
        governing_body_id="300459",
        department_name="Surat Road Maintenance Department",
        official_email="roads@surat-test.example.in",
        password=DEPT_B_PASS,
        confirm_password=DEPT_B_PASS,
    )

    dept_a_id = dept_a["department"]["department_id"]
    admin_a1 = dept_a["administrators"][0]["administration_id"]
    dept_b_id = dept_b["department"]["department_id"]
    admin_b1 = dept_b["administrators"][0]["administration_id"]

    cases = [
        # 2. Wrong password
        {"department_id": dept_a_id, "administration_id": admin_a1, "password": "WrongPassword!1"},
        # 3. Non-existent Department ID
        {"department_id": "MHPN999999", "administration_id": admin_a1, "password": DEPT_A_PASS},
        # 4. Non-existent Administration ID
        {"department_id": dept_a_id, "administration_id": "ADM-ZZZZZZZZ", "password": DEPT_A_PASS},
        # 5a. Cross-department Admin ID with Dept A password
        {"department_id": dept_a_id, "administration_id": admin_b1, "password": DEPT_A_PASS},
        # 5b. Cross-department Admin ID with Dept B password
        {"department_id": dept_a_id, "administration_id": admin_b1, "password": DEPT_B_PASS},
        # 5c. Dept B ID with Dept A Admin ID
        {"department_id": dept_b_id, "administration_id": admin_a1, "password": DEPT_A_PASS},
    ]

    messages = set()
    for payload in cases:
        res = client.post(LOGIN_URL, json=payload)
        body = res.get_json()
        assert res.status_code == 401, payload
        assert body["authenticated"] is False
        assert body["error"]["code"] == "INVALID_CREDENTIALS"
        messages.add(body["error"]["message"])

    # Uniform message prevents enumerating whether Department ID or Administration ID exists
    assert len(messages) == 1
    assert "Invalid login credentials" in next(iter(messages))
    assert client.get(ME_URL).status_code == 401


# --------------------------------------------------------- 6. Missing / invalid input
@pytest.mark.parametrize(
    "payload,expected_field",
    [
        ({"department_id": "", "administration_id": "ADM-23456789", "password": "secret"}, "department_id"),
        ({"department_id": "MHPN071201", "administration_id": "", "password": "secret"}, "administration_id"),
        ({"department_id": "MHPN071201", "administration_id": "ADM-23456789", "password": ""}, "password"),
        ({"department_id": "bad;drop", "administration_id": "ADM-23456789", "password": "secret"}, "department_id"),
    ],
)
def test_missing_or_malformed_credentials_return_400(client, payload, expected_field):
    res = client.post(LOGIN_URL, json=payload)
    body = res.get_json()
    assert res.status_code == 400
    assert expected_field in body["error"]["fields"]


# ---------------------------------------- 7 & 8. Inactive department & inactive admin
def test_inactive_department_blocks_login_only_when_password_matches(client, database):
    reg = register_sample_dept(client)
    dept_id = reg["department"]["department_id"]
    admin_1 = reg["administrators"][0]["administration_id"]

    with database.session() as s:
        s.execute(
            update(Department).where(Department.department_id == dept_id).values(status="INACTIVE")
        )
        s.commit()

    # Wrong password on inactive dept must STILL return 401 generic (no status leak!)
    wrong_pw = client.post(
        LOGIN_URL,
        json={"department_id": dept_id, "administration_id": admin_1, "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401

    # Valid password on inactive dept returns 403 account status message
    correct_pw = client.post(
        LOGIN_URL,
        json={"department_id": dept_id, "administration_id": admin_1, "password": DEPT_A_PASS},
    )
    assert correct_pw.status_code == 403
    assert correct_pw.get_json()["error"]["code"] == "ACCOUNT_INACTIVE"


def test_inactive_administrator_blocks_that_admin_but_allows_peers(client, database):
    reg = register_sample_dept(client)
    dept_id = reg["department"]["department_id"]
    admin_1 = reg["administrators"][0]["administration_id"]
    admin_2 = reg["administrators"][1]["administration_id"]

    with database.session() as s:
        s.execute(
            update(Administrator)
            .where(Administrator.administration_id == admin_2)
            .values(status="INACTIVE")
        )
        s.commit()

    res_inactive = client.post(
        LOGIN_URL,
        json={"department_id": dept_id, "administration_id": admin_2, "password": DEPT_A_PASS},
    )
    assert res_inactive.status_code == 403

    res_active = client.post(
        LOGIN_URL,
        json={"department_id": dept_id, "administration_id": admin_1, "password": DEPT_A_PASS},
    )
    assert res_active.status_code == 200


# ---------------- 9, 10, 11, 12. Session verification, refresh persistence & unauthorized
def test_session_persistence_me_endpoint_and_protected_portal(app):
    unauth_client = app.test_client()
    assert unauth_client.get(ME_URL).status_code == 401
    assert unauth_client.get(PORTAL_URL).status_code == 401

    auth_client = app.test_client()
    reg = register_sample_dept(auth_client)
    dept_id = reg["department"]["department_id"]
    admin_1 = reg["administrators"][0]["administration_id"]

    # Forged role/department fields in login body must be ignored in favor of MySQL values
    login_res = auth_client.post(
        LOGIN_URL,
        json={
            "department_id": dept_id,
            "administration_id": admin_1,
            "password": DEPT_A_PASS,
            "role": "SuperRoot",
            "department_name": "Forged Name",
        },
    )
    assert login_res.status_code == 200

    # Simulate multiple page refreshes calling GET /api/auth/me and GET /api/admin/portal
    for _ in range(3):
        me_res = auth_client.get(ME_URL)
        assert me_res.status_code == 200
        me_body = me_res.get_json()
        assert me_body["authenticated"] is True
        assert me_body["user"]["department_id"] == dept_id
        assert me_body["user"]["role"] == "Primary Admin"
        assert me_body["user"]["department_name"] == "Pune Road Infrastructure Department"

        portal_res = auth_client.get(PORTAL_URL)
        assert portal_res.status_code == 200
        assert portal_res.get_json()["portal"]["user"]["administration_id"] == admin_1


# ---------------------- 13 & 14. Logout, CSRF enforcement & replay invalidation
def test_logout_enforces_csrf_and_permanently_revokes_server_session(app):
    client = app.test_client()
    reg = register_sample_dept(client)
    dept_id = reg["department"]["department_id"]
    admin_1 = reg["administrators"][0]["administration_id"]

    login_res = client.post(
        LOGIN_URL,
        json={"department_id": dept_id, "administration_id": admin_1, "password": DEPT_A_PASS},
    )
    csrf_token = login_res.get_json()["csrf_token"]

    # Capture the raw Set-Cookie value before logout to test replay resistance!
    cookie_header = login_res.headers.get("Set-Cookie", "").split(";", 1)[0]
    cookie_name, cookie_val = cookie_header.split("=", 1)

    # Logout WITHOUT X-CSRF-Token must be blocked (403) while session stays active
    no_csrf_logout = client.post(LOGOUT_URL)
    assert no_csrf_logout.status_code == 403
    assert client.get(ME_URL).status_code == 200

    # Logout WITH valid X-CSRF-Token succeeds and clears session
    ok_logout = client.post(LOGOUT_URL, headers={"X-CSRF-Token": csrf_token})
    assert ok_logout.status_code == 200
    assert ok_logout.get_json()["authenticated"] is False

    # Subsequent requests on same client are denied
    assert client.get(ME_URL).status_code == 401
    assert client.get(PORTAL_URL).status_code == 401

    # Replaying the captured pre-logout cookie on a new client ALSO fails (server-side revocation!)
    replay_client = app.test_client()
    replay_client.set_cookie(cookie_name, cookie_val, domain="localhost")
    assert replay_client.get(ME_URL).status_code == 401
    assert replay_client.get(PORTAL_URL).status_code == 401


# ------------------------------------ Session fixation rotation check
def test_relogin_rotates_session_and_revokes_prior_session(app, database):
    client = app.test_client()
    reg = register_sample_dept(client)
    dept_id = reg["department"]["department_id"]
    admin_1 = reg["administrators"][0]["administration_id"]
    admin_2 = reg["administrators"][1]["administration_id"]

    r1 = client.post(
        LOGIN_URL,
        json={"department_id": dept_id, "administration_id": admin_1, "password": DEPT_A_PASS},
    )
    cookie_1 = r1.headers.get("Set-Cookie", "").split(";", 1)[0]

    # Logging in again on the same browser replaces cookie and revokes the first DB session
    r2 = client.post(
        LOGIN_URL,
        json={"department_id": dept_id, "administration_id": admin_2, "password": DEPT_A_PASS},
    )
    cookie_2 = r2.headers.get("Set-Cookie", "").split(";", 1)[0]
    assert cookie_1 != cookie_2
    assert client.get(ME_URL).get_json()["user"]["administration_id"] == admin_2

    with database.session() as s:
        sessions = s.scalars(select(AdminSession).order_by(AdminSession.id)).all()
        assert len(sessions) == 2
        assert sessions[0].revoked_at is not None
        assert sessions[1].revoked_at is None


# --------------------------------------------------- 15. Session expiration behavior
def test_expired_session_is_rejected_and_revoked(database, clock):
    cfg = Config(session_ttl_seconds=600)
    app = create_app(config=cfg, database=database, directory_service=FakeDirectory(), clock=clock)
    client = app.test_client()

    reg = register_sample_dept(client)
    dept_id = reg["department"]["department_id"]
    admin_1 = reg["administrators"][0]["administration_id"]

    assert (
        client.post(
            LOGIN_URL,
            json={"department_id": dept_id, "administration_id": admin_1, "password": DEPT_A_PASS},
        ).status_code
        == 200
    )
    assert client.get(ME_URL).status_code == 200

    # Advance clock past the 10-minute session TTL
    clock.moment = clock.moment + timedelta(seconds=601)
    expired_me = client.get(ME_URL)
    assert expired_me.status_code == 401
    assert "expired" in expired_me.get_json()["error"]["message"].lower()
    assert client.get(PORTAL_URL).status_code == 401


# ----------------- 16 & 17. All 4 administrators of one dept + multi-department isolation
def test_all_four_administrators_authenticate_with_common_password_and_distinct_roles(app):
    seed_client = app.test_client()
    dept_a = register_sample_dept(seed_client)
    dept_b = register_sample_dept(
        seed_client,
        state_id="9",
        district_id="600",
        governing_body_id="300600",
        department_name="Lucknow Road Assets Department",
        official_email="roads@lucknow-test.example.in",
        password=DEPT_B_PASS,
        confirm_password=DEPT_B_PASS,
    )

    expected_roles = ["Primary Admin", "Admin", "Admin", "Admin"]
    for idx, admin_entry in enumerate(dept_a["administrators"]):
        c = app.test_client()
        res = c.post(
            LOGIN_URL,
            json={
                "department_id": dept_a["department"]["department_id"],
                "administration_id": admin_entry["administration_id"],
                "password": DEPT_A_PASS,
            },
        )
        assert res.status_code == 200
        me = c.get(ME_URL).get_json()["user"]
        assert me["administration_id"] == admin_entry["administration_id"]
        assert me["role"] == expected_roles[idx]
        assert me["admin_number"] == idx + 1
        assert me["department_id"] == dept_a["department"]["department_id"]

    # Department B's administrators authenticate with DEPT_B_PASS and cannot use DEPT_A_PASS
    for admin_b in dept_b["administrators"]:
        c = app.test_client()
        fail_res = c.post(
            LOGIN_URL,
            json={
                "department_id": dept_b["department"]["department_id"],
                "administration_id": admin_b["administration_id"],
                "password": DEPT_A_PASS,
            },
        )
        assert fail_res.status_code == 401

        ok_res = c.post(
            LOGIN_URL,
            json={
                "department_id": dept_b["department"]["department_id"],
                "administration_id": admin_b["administration_id"],
                "password": DEPT_B_PASS,
            },
        )
        assert ok_res.status_code == 200
        assert c.get(ME_URL).get_json()["user"]["department_name"] == "Lucknow Road Assets Department"
