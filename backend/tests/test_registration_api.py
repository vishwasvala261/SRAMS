"""End-to-end tests for POST /api/departments/register (real DB transaction logic)."""

import re
import threading
from datetime import datetime

import pytest
from sqlalchemy import func, select, text

from app.models import Administrator, Department, DepartmentIdCounter
from app.services import registration_service
from app.services.id_generation_service import IST
from app.utils.security import verify_password
from tests.conftest import FakeDirectory, make_payload

URL = "/api/departments/register"
DEPT_ID_PATTERN = re.compile(r"^[A-Z]{2}[A-Z]{2}\d{4}\d{2,}$")


def post(client, **overrides):
    return client.post(URL, json=make_payload(**overrides))


def count(database, model):
    with database.session() as s:
        return s.scalar(select(func.count()).select_from(model))


# ------------------------------------------------------------------ happy path
def test_valid_registration_succeeds_and_persists(client, database):
    response = post(client)
    body = response.get_json()

    assert response.status_code == 201
    assert body["success"] is True
    assert body["department"]["department_id"] == "MHPN071201"
    assert body["department"]["department_name"] == "Pune Road Infrastructure Department"
    assert len(body["administrators"]) == 4
    assert count(database, Department) == 1
    assert count(database, Administrator) == 4


def test_department_id_format_state_city_and_backend_date(client, clock):
    clock.moment = datetime(2026, 11, 27, 9, 0, tzinfo=IST)
    r1 = post(client).get_json()
    assert r1["department"]["department_id"] == "MHPN271101"
    assert DEPT_ID_PATTERN.match(r1["department"]["department_id"])

    clock.moment = datetime(2026, 12, 15, 9, 0, tzinfo=IST)
    r2 = post(
        client,
        state_id="24",
        district_id="459",
        governing_body_id="300459",
        official_email="surat@test.example.in",
        department_name="Surat Roads Department",
    ).get_json()
    assert r2["department"]["department_id"] == "GJSR151201"

    r3 = post(
        client,
        state_id="9",
        district_id="600",
        governing_body_id="300600",
        official_email="lucknow@test.example.in",
        department_name="Lucknow Roads Department",
    ).get_json()
    assert r3["department"]["department_id"] == "UPLC151201"


def test_client_supplied_date_and_ids_are_ignored(client):
    body = post(client, department_id="HACK010101", registration_date="2000-01-01", ddmm="0101").get_json()
    assert body["department"]["department_id"] == "MHPN071201"


def test_forged_names_are_ignored_canonical_names_from_directory(client, database):
    post(client, state_name="Fake State", district_name="Fake City", governing_body_name="Fake Body")
    with database.session() as s:
        dept = s.scalars(select(Department)).one()
    assert (dept.state_name, dept.district_name, dept.governing_body_name) == (
        "Maharashtra",
        "Pune",
        "Pune Municipal Corporation",
    )


# ------------------------------------------------------------- serial numbers
def test_serial_increments_for_same_prefix_and_day(client):
    body_types = ["Municipal Corporation", "Municipal Council", "Nagar Panchayat"]
    ids = [
        post(
            client,
            official_email=f"d{i}@test.example.in",
            department_name=f"Roads Dept {i}",
            governing_body_type=body_types[i - 1],
        ).get_json()["department"]["department_id"]
        for i in range(1, 4)
    ]
    assert ids == ["MHPN071201", "MHPN071202", "MHPN071203"]


def test_serial_grows_beyond_99_without_reset(client, database):
    with database.engine.begin() as conn:
        conn.execute(text("INSERT INTO department_id_counters (prefix, last_serial) VALUES ('MHPN0712', 99)"))
    first = post(client).get_json()["department"]["department_id"]
    second = post(
        client,
        official_email="b@test.example.in",
        department_name="Second Dept",
        governing_body_type="Municipal Council",
    ).get_json()
    assert first == "MHPN0712100"
    assert second["department"]["department_id"] == "MHPN0712101"


def test_same_ddmm_in_a_later_year_never_reuses_an_id(client, clock):
    first = post(client).get_json()["department"]["department_id"]
    clock.moment = datetime(2027, 12, 7, 11, 30, tzinfo=IST)  # same DDMM, next year
    second = post(
        client,
        official_email="next-year@test.example.in",
        department_name="Another Dept",
        governing_body_type="Municipal Council",
    ).get_json()["department"]["department_id"]
    assert first == "MHPN071201"
    assert second == "MHPN071202"


def test_different_bodies_with_same_city_code_do_not_collide(client):
    a = post(client).get_json()["department"]["department_id"]  # Pune -> PU
    b = post(
        client,
        governing_body_id="251528",  # Pimpri Chinchwad -> PM, different prefix
        official_email="pcmc@test.example.in",
        department_name="PCMC Roads",
    ).get_json()["department"]["department_id"]
    assert a != b and a.startswith("MHPN") and b.startswith("MHPM")


# ------------------------------------------------------------ administrators
def test_exactly_four_administrators_with_correct_roles(client, database):
    body = post(client).get_json()
    ids = [a["administration_id"] for a in body["administrators"]]
    assert len(ids) == 4 and len(set(ids)) == 4
    assert [a["admin_number"] for a in body["administrators"]] == [1, 2, 3, 4]
    assert [a["role"] for a in body["administrators"]] == ["Primary Admin", "Admin", "Admin", "Admin"]

    with database.session() as s:
        dept = s.scalars(select(Department)).one()
        admins = s.scalars(select(Administrator).order_by(Administrator.admin_number)).all()
    assert len(admins) == 4
    assert all(a.department_id == dept.department_id for a in admins)
    assert admins[0].role == "Primary Admin"
    assert {a.role for a in admins[1:]} == {"Admin"}
    assert {a.administration_id for a in admins} == set(ids)


def test_administration_ids_unique_across_departments(client):
    a = post(client).get_json()["administrators"]
    b = post(
        client,
        official_email="x@test.example.in",
        department_name="Other Dept",
        governing_body_id="251528",
    ).get_json()["administrators"]
    assert not ({x["administration_id"] for x in a} & {x["administration_id"] for x in b})


# ---------------------------------------------------------------- password
def test_password_is_hashed_and_never_stored_or_returned(client, database):
    password = "Str0ng!Passw0rd"
    response = post(client)
    raw = response.get_data(as_text=True)
    assert password not in raw and "password" not in raw.lower() and "hash" not in raw.lower()

    with database.engine.connect() as conn:
        rows = conn.execute(text("SELECT * FROM departments")).mappings().all()
        admin_rows = conn.execute(text("SELECT * FROM administrators")).mappings().all()
    assert not any(password in str(v) for r in rows for v in r.values())
    assert not any(password in str(v) for r in admin_rows for v in r.values())
    assert "password" not in {c.lower() for r in admin_rows[:1] for c in r.keys()}  # no password column on admins

    stored = rows[0]["password_hash"]
    assert stored != password and stored.startswith(("scrypt:", "pbkdf2:"))
    assert verify_password(stored, password) is True
    assert verify_password(stored, "wrong-password") is False


def test_same_password_gives_different_hashes(client, database):
    post(client)
    post(
        client,
        official_email="y@test.example.in",
        department_name="Another Dept",
        governing_body_id="251528",
    )
    with database.session() as s:
        hashes = s.scalars(select(Department.password_hash)).all()
    assert len(set(hashes)) == 2  # per-hash random salt


# -------------------------------------------------------------- validation
@pytest.mark.parametrize(
    "overrides,field",
    [
        ({"department_name": "ab"}, "department_name"),
        ({"department_head": ""}, "department_head"),
        ({"official_email": "not-an-email"}, "official_email"),
        ({"contact_number": "12ab"}, "contact_number"),
        ({"password": "short", "confirm_password": "short"}, "password"),
        ({"confirm_password": "Different!Pass1"}, "confirm_password"),
        ({"state_id": ""}, "state_id"),
        ({"governing_body_id": "bad id; DROP TABLE"}, "governing_body_id"),
    ],
)
def test_invalid_input_is_rejected_with_field_errors(client, database, overrides, field):
    response = post(client, **overrides)
    body = response.get_json()
    assert response.status_code == 400
    assert body["success"] is False and field in body["error"]["fields"]
    assert count(database, Department) == 0


def test_non_json_and_non_object_bodies_are_rejected(client):
    assert client.post(URL, data="nope", content_type="text/plain").status_code == 400
    assert client.post(URL, json=["a", "list"]).status_code == 400


def test_jurisdiction_not_in_directory_is_rejected(client, database):
    for overrides in (
        {"state_id": "11"},  # unknown state
        {"district_id": "999"},  # district not in state
        {"governing_body_id": "000000"},  # body not in district/type
        {"governing_body_type": "ZILLA_PARISHAD"},  # body not under that type
        {"governing_body_type": "NOT_A_TYPE"},
    ):
        response = post(client, **overrides)
        assert response.status_code == 422, overrides
        assert response.get_json()["error"]["code"] == "JURISDICTION_NOT_VERIFIED"
    assert count(database, Department) == 0


def test_fallback_directory_data_is_never_accepted(database, clock):
    from app import create_app
    from app.config import Config

    app = create_app(Config(), database=database, directory_service=FakeDirectory(source="fallback"), clock=clock)
    response = app.test_client().post(URL, json=make_payload())
    assert response.status_code == 422
    assert count(database, Department) == 0


# --------------------------------------------------------------- duplicates
def test_duplicate_email_is_rejected(client, database):
    assert post(client).status_code == 201
    response = post(client, department_name="Completely Different Name", official_email="ROADS@pune-test.example.in")
    assert response.status_code == 409
    assert "official_email" in response.get_json()["error"]["fields"]
    assert count(database, Department) == 1 and count(database, Administrator) == 4


def test_duplicate_department_name_for_same_body_is_rejected(client, database):
    assert post(client).status_code == 201
    response = post(
        client,
        official_email="other@test.example.in",
        department_name="  pune ROAD infrastructure  department ",
    )
    assert response.status_code == 409
    assert count(database, Department) == 1


def test_same_name_allowed_for_a_different_body(client):
    assert post(client).status_code == 201
    response = post(
        client,
        governing_body_id="251528",
        official_email="other@test.example.in",
    )
    assert response.status_code == 201


# ---------------------------------------------------------- failure handling
def test_failed_insert_rolls_back_entire_transaction(client, app, database, monkeypatch):
    original = registration_service.RegistrationService._create_administrators

    def explode_midway(self, session, department):
        original(self, session, department)  # departments + 4 admins + counter all written...
        raise RuntimeError("simulated failure before commit")  # ...then fail before COMMIT

    monkeypatch.setattr(registration_service.RegistrationService, "_create_administrators", explode_midway)
    response = post(client)

    assert response.status_code == 500
    assert count(database, Department) == 0
    assert count(database, Administrator) == 0
    assert count(database, DepartmentIdCounter) == 0  # serial reservation rolled back too

    monkeypatch.undo()  # the number that was rolled back is handed out again (no gaps)
    assert post(client).get_json()["department"]["department_id"] == "MHPN071201"


def test_errors_never_leak_internal_details(client, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("SELECT * FROM secrets; password=hunter2 at /srv/app.py line 9")

    monkeypatch.setattr(registration_service, "next_department_id", boom)
    response = post(client)
    text_body = response.get_data(as_text=True)
    assert response.status_code == 500
    assert "Unable to complete registration" in text_body
    for leaked in ("SELECT", "hunter2", "Traceback", "/srv/app.py", "RuntimeError"):
        assert leaked not in text_body


def test_database_not_configured_returns_generic_error(clock):
    from app import create_app
    from app.config import Config
    from app.database import Database

    app = create_app(Config(), database=Database(None), directory_service=FakeDirectory(), clock=clock)
    response = app.test_client().post(URL, json=make_payload())
    assert response.status_code == 503
    assert "Unable to complete registration" in response.get_json()["error"]["message"]


# -------------------------------------------------------------- concurrency
def test_concurrent_registrations_never_share_a_department_id(app, database):
    workers = 12
    barrier = threading.Barrier(workers)
    results, errors = [], []

    def register(i):
        client = app.test_client()
        barrier.wait()
        response = client.post(
            URL,
            json=make_payload(
                official_email=f"c{i}@test.example.in",
                department_name=f"Concurrent Dept {i}",
                governing_body_id=str(251520 + i),
            ),
        )
        (results if response.status_code == 201 else errors).append(response)

    threads = [threading.Thread(target=register, args=(i,)) for i in range(workers)]
    [t.start() for t in threads]
    [t.join() for t in threads]

    assert not errors, [e.get_data(as_text=True) for e in errors]
    ids = [r.get_json()["department"]["department_id"] for r in results]
    assert len(ids) == workers == len(set(ids))
    assert sorted(ids) == [f"MHPN0712{n:02d}" for n in range(1, workers + 1)]  # contiguous, no gaps
    assert count(database, Administrator) == workers * 4
    with database.session() as s:
        admin_ids = s.scalars(select(Administrator.administration_id)).all()
    assert len(admin_ids) == len(set(admin_ids))


def test_concurrent_identical_submissions_register_only_once(app, database):
    workers = 6
    barrier = threading.Barrier(workers)
    statuses = []

    def register():
        client = app.test_client()
        barrier.wait()
        statuses.append(client.post(URL, json=make_payload()).status_code)

    threads = [threading.Thread(target=register) for _ in range(workers)]
    [t.start() for t in threads]
    [t.join() for t in threads]

    assert statuses.count(201) == 1
    assert all(s in (201, 409) for s in statuses), statuses
    assert count(database, Department) == 1 and count(database, Administrator) == 4


# --------------------------------------------------------- schema constraints
def test_database_enforces_unique_department_id(database):
    from sqlalchemy.exc import IntegrityError

    def make(email, key):
        return Department(
            department_id="MHPN071201", department_name="X Dept", department_name_key=key,
            department_head="Head", official_email=email, contact_number="9000000000",
            state_code="27", state_name="Maharashtra", district_id="490", district_name="Pune",
            governing_body_id=key, governing_body_name="Body", governing_body_name_key=key,
            governing_body_type="MUNICIPAL_CORPORATION",
            password_hash="x",
        )

    with database.session() as s:
        s.add(make("a@x.in", "k1"))
        s.commit()
        s.add(make("b@x.in", "k2"))
        with pytest.raises(IntegrityError):
            s.commit()


def test_duplicate_municipal_body_rules_and_check_endpoint(app, client):
    directory_service = app.extensions["srams"]["directory"]
    # Extend the fake directory with multiple body types in District X (490) and District Y (491)
    orig_get_districts = directory_service.get_districts
    orig_get_bodies = directory_service.get_governing_bodies

    def custom_districts(state_id):
        res = orig_get_districts(state_id)
        if state_id == "27":
            items = list(res.get("items", []))
            if not any(d["code"] == "491" for d in items):
                items.append({"code": "491", "name": "District Y"})
            return {"items": items, "meta": res.get("meta", {})}
        return res

    def custom_bodies(district_id, body_type, state_id=None):
        if district_id == "490" and body_type == "MUNICIPAL_CORPORATION":
            return {"items": [{"code": "MCORP-X", "name": "Municipal Corporation X"}], "meta": {"source": "live"}}
        if district_id == "490" and body_type == "MUNICIPAL_COUNCIL":
            return {"items": [{"code": "MCOUN-X", "name": "Municipal Council X"}], "meta": {"source": "live"}}
        if district_id == "490" and body_type == "NAGAR_PANCHAYAT":
            return {"items": [{"code": "NP-Y", "name": "Nagar Panchayat Y"}], "meta": {"source": "live"}}
        if district_id == "491" and body_type == "MUNICIPAL_CORPORATION":
            return {"items": [{"code": "MCORP-X-491", "name": "Municipal Corporation X"}], "meta": {"source": "live"}}
        return orig_get_bodies(district_id, body_type, state_id=state_id)

    directory_service.get_districts = custom_districts
    directory_service.get_governing_bodies = custom_bodies

    def reg_payload(district_id, body_type, body_id, dept_name, email):
        return {
            "state_id": "27",
            "district_id": district_id,
            "governing_body_type": body_type,
            "governing_body_id": body_id,
            "department_name": dept_name,
            "department_head": "Head Officer",
            "official_email": email,
            "contact_number": "9876543210",
            "password": "Password@123",
            "confirm_password": "Password@123",
        }

    # 1. Register Municipal Corporation X in District X -> allowed
    r1 = client.post("/api/departments/register", json=reg_payload("490", "MUNICIPAL_CORPORATION", "MCORP-X", "Roads Dept 1", "r1@gov.in"))
    assert r1.status_code == 201

    # Check endpoint reports exists=True
    chk = client.get("/api/departments/check-municipal-body?state_id=27&district_id=490&governing_body_type=MUNICIPAL_CORPORATION&governing_body_name=%20municipal%20corporation%20x%20")
    assert chk.status_code == 200
    assert chk.get_json()["exists"] is True
    assert "already registered with SRAMS" in chk.get_json()["message"]

    # 2. Register Municipal Corporation X again in District X -> blocked (409)
    r2 = client.post("/api/departments/register", json=reg_payload("490", "MUNICIPAL_CORPORATION", "MCORP-X", "Roads Dept 2", "r2@gov.in"))
    assert r2.status_code == 409
    assert "already registered with SRAMS" in r2.get_json()["error"]["message"]

    # 3. Register Municipal Council X in District X -> allowed
    r3 = client.post("/api/departments/register", json=reg_payload("490", "MUNICIPAL_COUNCIL", "MCOUN-X", "Council Roads 1", "r3@gov.in"))
    assert r3.status_code == 201

    # 4. Register Municipal Council X again in District X -> blocked
    r4 = client.post("/api/departments/register", json=reg_payload("490", "MUNICIPAL_COUNCIL", "MCOUN-X", "Council Roads 2", "r4@gov.in"))
    assert r4.status_code == 409

    # 5. Register Nagar Panchayat Y in District X -> allowed
    r5 = client.post("/api/departments/register", json=reg_payload("490", "NAGAR_PANCHAYAT", "NP-Y", "NP Roads 1", "r5@gov.in"))
    assert r5.status_code == 201

    # 6. Register Municipal Corporation X in another district (491) -> allowed
    r6 = client.post("/api/departments/register", json=reg_payload("491", "MUNICIPAL_CORPORATION", "MCORP-X-491", "Dist Y Roads", "r6@gov.in"))
    assert r6.status_code == 201


def test_concurrent_municipal_body_registration_only_one_succeeds(app):
    from concurrent.futures import ThreadPoolExecutor

    def submit(idx):
        with app.test_client() as c:
            return c.post(
                "/api/departments/register",
                json=make_payload(
                    department_name=f"Concurrent Dept {idx}",
                    official_email=f"concurrent{idx}@gov.in",
                ),
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(submit, [1, 2]))

    assert sorted(statuses) == [201, 409]
