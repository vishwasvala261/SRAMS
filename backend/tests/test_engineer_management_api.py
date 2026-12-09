"""
End-to-end tests for Civil Engineer Management & Account Creation:
  - GET  /api/admin/engineers
  - POST /api/admin/engineers
"""

import re
import threading
from datetime import datetime

import pytest
from sqlalchemy import func, select, text

from app.models import Engineer, EngineerSequenceCounter
from app.services import engineer_service
from app.services.id_generation_service import IST
from app.utils.security import verify_password
from tests.conftest import make_payload

REGISTER_URL = "/api/departments/register"
LOGIN_URL = "/api/auth/login"
ENGINEERS_URL = "/api/admin/engineers"

DEPT_PASS = "CivicRoad@2026!"
ENGINEER_ID_PATTERN = re.compile(r"^\d{2}[A-Z]{2}CER\d{3,}[A-Z]{2}\d{4}$")


def make_engineer_payload(**overrides):
    payload = {
        "full_name": "Aarav Patel",
        "date_of_birth": "1995-05-14",
        "mobile_number": "9876543210",
        "email": "aarav.patel@gandhinagar.example.in",
        "qualification": "B.Tech in Civil Engineering",
        "joining_date": "2026-11-27",
    }
    payload.update(overrides)
    return payload


def register_and_login(app, admin_index=0, **dept_overrides):
    reg_client = app.test_client()
    params = {"password": DEPT_PASS, "confirm_password": DEPT_PASS}
    params.update(dept_overrides)
    reg_res = reg_client.post(REGISTER_URL, json=make_payload(**params))
    assert reg_res.status_code == 201, reg_res.get_data(as_text=True)
    reg = reg_res.get_json()

    auth_client = app.test_client()
    login_res = auth_client.post(
        LOGIN_URL,
        json={
            "department_id": reg["department"]["department_id"],
            "administration_id": reg["administrators"][admin_index]["administration_id"],
            "password": DEPT_PASS,
        },
    )
    assert login_res.status_code == 200
    csrf_token = login_res.get_json()["csrf_token"]
    return reg, auth_client, csrf_token


def count_engineers(database) -> int:
    with database.session() as s:
        return s.scalar(select(func.count()).select_from(Engineer))


# ------------------------------- 1. Spec example, ID format, password hashing & listing
def test_primary_admin_creates_engineer_matching_exact_spec_id_and_hashed_password(app, database):
    reg, client, csrf = register_and_login(
        app,
        state_id="24",
        district_id="446",
        governing_body_id="300446",
        department_name="Gandhinagar Roads & Buildings Department",
        official_email="roads@gandhinagar-test.example.in",
    )

    # Empty state initially (no fabricated engineer records)
    initial_list = client.get(ENGINEERS_URL)
    assert initial_list.status_code == 200
    assert initial_list.get_json()["engineers"] == []

    # Create first engineer on 2026 clock with joining date 27 November
    create_res = client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(),
        headers={"X-CSRF-Token": csrf},
    )
    body = create_res.get_json()
    assert create_res.status_code == 201, create_res.get_data(as_text=True)
    assert body["success"] is True

    eng = body["engineer"]
    creds = body["credentials"]
    assert eng["engineer_id"] == "26GJCER001GN2711"
    assert creds["engineer_id"] == "26GJCER001GN2711"
    assert ENGINEER_ID_PATTERN.match(eng["engineer_id"])
    assert eng["full_name"] == "Aarav Patel"
    assert eng["department_id"] == reg["department"]["department_id"]
    assert eng["department_name"] == "Gandhinagar Roads & Buildings Department"
    assert eng["state"] == "Gujarat"
    assert eng["district"] == "Gandhinagar"
    assert eng["qualification"] == "B.Tech in Civil Engineering"
    assert eng["joining_date"] == "2026-11-27"

    # Temporary password complexity & non-derivation checks
    temp_pw = creds["temporary_password"]
    assert len(temp_pw) == 12
    assert any(c.isupper() for c in temp_pw)
    assert any(c.islower() for c in temp_pw)
    assert any(c.isdigit() for c in temp_pw)
    assert any(not c.isalnum() for c in temp_pw)
    for forbidden in ("aarav", "patel", "987654", "2711", "1995", "26gjcer"):
        assert forbidden not in temp_pw.lower()

    # Never expose password_hash in creation response
    raw_create_text = create_res.get_data(as_text=True)
    assert "password_hash" not in raw_create_text and "scrypt:" not in raw_create_text

    # Database stores only hashed password, never plaintext temporary password
    with database.engine.connect() as conn:
        db_row = conn.execute(text("SELECT * FROM engineers")).mappings().one()
    assert not any(temp_pw in str(v) for v in db_row.values())
    assert db_row["password_hash"].startswith(("scrypt:", "pbkdf2:"))
    assert verify_password(db_row["password_hash"], temp_pw) is True
    assert verify_password(db_row["password_hash"], "WrongTempPass!1") is False

    # Listing returns the created engineer and NEVER exposes temporary_password or password_hash
    list_res = client.get(ENGINEERS_URL)
    list_body = list_res.get_json()
    list_raw = list_res.get_data(as_text=True)
    assert list_res.status_code == 200
    assert len(list_body["engineers"]) == 1
    assert list_body["engineers"][0]["engineer_id"] == "26GJCER001GN2711"
    assert temp_pw not in list_raw
    assert "temporary_password" not in list_raw
    assert "password_hash" not in list_raw


# ----------------------------------------------- 2. Authorization & CSRF enforcement
def test_only_primary_administrator_can_create_engineers_and_csrf_is_enforced(app, database):
    unauth = app.test_client()
    assert unauth.get(ENGINEERS_URL).status_code == 401
    assert unauth.post(ENGINEERS_URL, json=make_engineer_payload()).status_code == 401

    reg, primary_client, primary_csrf = register_and_login(app, admin_index=0)

    # Missing CSRF token on POST must be blocked with 403
    no_csrf = primary_client.post(ENGINEERS_URL, json=make_engineer_payload())
    assert no_csrf.status_code == 403
    assert no_csrf.get_json()["error"]["code"] == "CSRF_INVALID"
    assert count_engineers(database) == 0

    # Non-Primary Administrators (slots 2, 3, 4 -> role "Admin") MUST be rejected with 403
    for slot_idx in (1, 2, 3):
        c = app.test_client()
        login_res = c.post(
            LOGIN_URL,
            json={
                "department_id": reg["department"]["department_id"],
                "administration_id": reg["administrators"][slot_idx]["administration_id"],
                "password": DEPT_PASS,
            },
        )
        assert login_res.status_code == 200
        slot_csrf = login_res.get_json()["csrf_token"]

        # Can view department's engineer list
        assert c.get(ENGINEERS_URL).status_code == 200

        # Cannot create engineer accounts even with valid session + valid CSRF + forged role
        forbidden_res = c.post(
            ENGINEERS_URL,
            json=make_engineer_payload(
                email=f"attempt{slot_idx}@pune.example.in",
                role="Primary Admin",
                admin_number=1,
            ),
            headers={"X-CSRF-Token": slot_csrf},
        )
        assert forbidden_res.status_code == 403
        assert forbidden_res.get_json()["error"]["code"] == "FORBIDDEN"

    # Zero sequence consumed by rejected attempts; Primary Admin still gets 001
    assert count_engineers(database) == 0
    ok_res = primary_client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(),
        headers={"X-CSRF-Token": primary_csrf},
    )
    assert ok_res.status_code == 201
    assert ok_res.get_json()["engineer"]["engineer_id"] == "26MHCER001PN2711"


# ---------------------------- 3. Automatic department inheritance & department isolation
def test_forged_department_fields_ignored_and_engineer_listing_isolated_by_department(app):
    reg_a, client_a, csrf_a = register_and_login(app)
    reg_b, client_b, csrf_b = register_and_login(
        app,
        state_id="9",
        district_id="600",
        governing_body_id="300600",
        department_name="Lucknow Road Infrastructure Department",
        official_email="roads@lucknow-test.example.in",
    )

    # Dept A attempts to forge Dept B's department_id, state, district, and engineer_id
    res_a = client_a.post(
        ENGINEERS_URL,
        json=make_engineer_payload(
            email="eng.a@pune.example.in",
            department_id=reg_b["department"]["department_id"],
            department_name="Forged Dept",
            state="Uttar Pradesh",
            state_code="9",
            district="Lucknow",
            engineer_id="99XXCER999XX0101",
            sequence=999,
        ),
        headers={"X-CSRF-Token": csrf_a},
    )
    assert res_a.status_code == 201
    eng_a = res_a.get_json()["engineer"]
    assert eng_a["department_id"] == reg_a["department"]["department_id"]
    assert eng_a["state"] == "Maharashtra"
    assert eng_a["district"] == "Pune"
    assert eng_a["engineer_id"] == "26MHCER001PN2711"

    # Dept B creates its own first engineer -> gets its own independent 001 sequence
    res_b = client_b.post(
        ENGINEERS_URL,
        json=make_engineer_payload(
            full_name="Rohan Verma",
            email="rohan.verma@lucknow.example.in",
            joining_date="2026-10-15",
        ),
        headers={"X-CSRF-Token": csrf_b},
    )
    assert res_b.status_code == 201
    eng_b = res_b.get_json()["engineer"]
    assert eng_b["engineer_id"] == "26UPCER001LC1510"

    # Strict cross-department listing isolation
    list_a = client_a.get(ENGINEERS_URL).get_json()["engineers"]
    list_b = client_b.get(ENGINEERS_URL).get_json()["engineers"]
    assert [e["engineer_id"] for e in list_a] == ["26MHCER001PN2711"]
    assert [e["engineer_id"] for e in list_b] == ["26UPCER001LC1510"]


# ---------------------------- 4. Sequence increments & no reset across calendar years
def test_sequence_increments_and_does_not_reset_across_calendar_years(app, clock):
    clock.moment = datetime(2026, 12, 20, 10, 0, tzinfo=IST)
    _reg, client, csrf = register_and_login(app)

    r1 = client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(email="e1@pune.example.in", joining_date="2026-11-27"),
        headers={"X-CSRF-Token": csrf},
    ).get_json()
    r2 = client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(email="e2@pune.example.in", joining_date="2026-12-05"),
        headers={"X-CSRF-Token": csrf},
    ).get_json()

    assert r1["engineer"]["engineer_id"] == "26MHCER001PN2711"
    assert r2["engineer"]["engineer_id"] == "26MHCER002PN0512"

    # Roll clock into 2027 (within 8-hour session or fresh login in 2027)
    clock.moment = datetime(2027, 1, 10, 10, 0, tzinfo=IST)
    relogin = client.post(
        LOGIN_URL,
        json={
            "department_id": _reg["department"]["department_id"],
            "administration_id": _reg["administrators"][0]["administration_id"],
            "password": DEPT_PASS,
        },
    )
    csrf_2027 = relogin.get_json()["csrf_token"]

    r3 = client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(email="e3@pune.example.in", joining_date="2027-01-10"),
        headers={"X-CSRF-Token": csrf_2027},
    ).get_json()

    # YY updates to 27 while sequence continues at 003 without resetting!
    assert r3["engineer"]["engineer_id"] == "27MHCER003PN1001"


# --------------------------------------------- 5. Field validations & Other (Specify)
@pytest.mark.parametrize(
    "overrides,expected_field",
    [
        ({"full_name": ""}, "full_name"),
        ({"full_name": "Engineer 123"}, "full_name"),
        ({"date_of_birth": ""}, "date_of_birth"),
        ({"date_of_birth": "2026-12-30"}, "date_of_birth"),  # future DOB
        ({"date_of_birth": "2015-01-01"}, "date_of_birth"),  # under 18
        ({"mobile_number": ""}, "mobile_number"),
        ({"mobile_number": "12345"}, "mobile_number"),
        ({"mobile_number": "1234567890"}, "mobile_number"),  # invalid leading digit
        ({"email": ""}, "email"),
        ({"email": "not-an-email"}, "email"),
        ({"qualification": ""}, "qualification"),
        ({"qualification": "B.Arch"}, "qualification"),
        ({"qualification": "Other (Specify)", "other_qualification": ""}, "other_qualification"),
        ({"joining_date": ""}, "joining_date"),
        ({"date_of_birth": "2002-06-01", "joining_date": "2018-06-01"}, "joining_date"),
    ],
)
def test_invalid_engineer_inputs_rejected_without_consuming_sequence(
    app, database, overrides, expected_field
):
    _reg, client, csrf = register_and_login(app)
    res = client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(**overrides),
        headers={"X-CSRF-Token": csrf},
    )
    body = res.get_json()
    assert res.status_code == 400, overrides
    assert expected_field in body["error"]["fields"]
    assert count_engineers(database) == 0


def test_other_qualification_and_duplicate_email_handling(app, database):
    _reg, client, csrf = register_and_login(app)

    res_other = client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(
            email="phd.eng@pune.example.in",
            qualification="Other (Specify)",
            other_qualification="Ph.D. in Pavement & Bridge Engineering",
            mobile_number="+91 98230 11223",
        ),
        headers={"X-CSRF-Token": csrf},
    )
    assert res_other.status_code == 201
    other_body = res_other.get_json()["engineer"]
    assert other_body["qualification"] == "Ph.D. in Pavement & Bridge Engineering"
    assert other_body["qualification_option"] == "Other (Specify)"
    assert other_body["other_qualification"] == "Ph.D. in Pavement & Bridge Engineering"

    with database.session() as s:
        stored_eng = s.scalar(
            select(Engineer).where(Engineer.engineer_id == other_body["engineer_id"])
        )
        assert stored_eng.qualification == "Other (Specify)"
        assert stored_eng.other_qualification == "Ph.D. in Pavement & Bridge Engineering"
        counter = s.scalar(
            select(EngineerSequenceCounter).where(
                EngineerSequenceCounter.department_id == stored_eng.department_id
            )
        )
        assert counter.last_sequence == 1

    # Duplicate email rejected with 409 without consuming sequence 002
    dup_res = client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(email="PHD.ENG@pune.example.in"),
        headers={"X-CSRF-Token": csrf},
    )
    assert dup_res.status_code == 409
    assert "email" in dup_res.get_json()["error"]["fields"]
    assert "already exist" in dup_res.get_json()["error"]["message"].lower()

    # Next valid creation receives sequence 002 (no gap!)
    next_res = client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(email="second@pune.example.in"),
        headers={"X-CSRF-Token": csrf},
    )
    assert next_res.status_code == 201
    assert next_res.get_json()["engineer"]["engineer_id"] == "26MHCER002PN2711"
    assert count_engineers(database) == 2

    with database.session() as s:
        stored_second = s.scalar(
            select(Engineer).where(Engineer.engineer_id == "26MHCER002PN2711")
        )
        assert stored_second.qualification == "B.Tech in Civil Engineering"
        assert stored_second.other_qualification is None
        counter = s.scalar(
            select(EngineerSequenceCounter).where(
                EngineerSequenceCounter.department_id == stored_second.department_id
            )
        )
        assert counter.last_sequence == 2


# ------------------------------------- 6. Concurrency & global Engineer ID uniqueness
def test_concurrent_engineer_creations_receive_unique_contiguous_sequences(app, database):
    reg, _c, _csrf = register_and_login(app)
    dept_id = reg["department"]["department_id"]
    primary_admin_id = reg["administrators"][0]["administration_id"]

    workers = 8
    sessions = []
    for _ in range(workers):
        c = app.test_client()
        r = c.post(
            LOGIN_URL,
            json={
                "department_id": dept_id,
                "administration_id": primary_admin_id,
                "password": DEPT_PASS,
            },
        )
        assert r.status_code == 200
        sessions.append((c, r.get_json()["csrf_token"]))

    barrier = threading.Barrier(workers)
    results, errors = [], []

    def worker(idx):
        client_i, csrf_i = sessions[idx]
        barrier.wait()
        res = client_i.post(
            ENGINEERS_URL,
            json=make_engineer_payload(
                full_name=f"Civil Engineer {chr(65 + idx)}",
                email=f"concurrent.{idx}@pune.example.in",
                joining_date="2026-11-27",
            ),
            headers={"X-CSRF-Token": csrf_i},
        )
        (results if res.status_code == 201 else errors).append(res)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, [e.get_data(as_text=True) for e in errors]
    ids = [r.get_json()["engineer"]["engineer_id"] for r in results]
    passwords = [r.get_json()["credentials"]["temporary_password"] for r in results]

    assert len(ids) == workers == len(set(ids))
    assert sorted(ids) == [f"26MHCER{n:03d}PN2711" for n in range(1, workers + 1)]
    assert len(set(passwords)) == workers
    assert count_engineers(database) == workers


def test_two_departments_in_same_district_never_produce_duplicate_engineer_ids(app):
    _reg_1, client_1, csrf_1 = register_and_login(
        app,
        governing_body_id="251530",  # Pune Municipal Corporation (District: Pune)
        official_email="pmc@pune-test.example.in",
        department_name="PMC Roads Division",
    )
    _reg_2, client_2, csrf_2 = register_and_login(
        app,
        governing_body_id="251528",  # Pimpri Chinchwad Municipal Corporation (District: Pune)
        official_email="pcmc@pune-test.example.in",
        department_name="PCMC Roads Division",
    )

    r1 = client_1.post(
        ENGINEERS_URL,
        json=make_engineer_payload(email="pmc.e1@pune.example.in", joining_date="2026-11-27"),
        headers={"X-CSRF-Token": csrf_1},
    )
    r2 = client_2.post(
        ENGINEERS_URL,
        json=make_engineer_payload(email="pcmc.e1@pune.example.in", joining_date="2026-11-27"),
        headers={"X-CSRF-Token": csrf_2},
    )
    assert r1.status_code == 201 and r2.status_code == 201
    id1 = r1.get_json()["engineer"]["engineer_id"]
    id2 = r2.get_json()["engineer"]["engineer_id"]
    assert id1 != id2
    assert ENGINEER_ID_PATTERN.match(id1) and ENGINEER_ID_PATTERN.match(id2)


# ------------------------------------ 7. Transaction rollback & internal error hygiene
def test_internal_error_rolls_back_and_never_leaks_technical_details(
    app, database, monkeypatch
):
    _reg, client, csrf = register_and_login(app)

    def boom(*_a, **_k):
        raise RuntimeError("INSERT INTO engineers VALUES ('secret_sql_error') at /srv/db.py")

    monkeypatch.setattr(engineer_service, "build_engineer_id", boom)
    res = client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(),
        headers={"X-CSRF-Token": csrf},
    )
    raw = res.get_data(as_text=True)
    assert res.status_code == 500
    assert count_engineers(database) == 0
    assert "Unable to create the account right now" in res.get_json()["error"]["message"]
    for leaked in (
        "INSERT INTO",
        "secret_sql_error",
        "RuntimeError",
        "/srv/db.py",
        "Traceback",
        "engineers",
        "department_sequence",
    ):
        assert leaked not in raw

    # After recovery, sequence starts cleanly at 001
    monkeypatch.undo()
    ok = client.post(
        ENGINEERS_URL,
        json=make_engineer_payload(),
        headers={"X-CSRF-Token": csrf},
    )
    assert ok.status_code == 201
    assert ok.get_json()["engineer"]["engineer_id"] == "26MHCER001PN2711"
