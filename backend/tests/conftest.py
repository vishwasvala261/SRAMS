"""
Shared fixtures.

By default tests run on a throw-away SQLite file. Set TEST_DATABASE_URL to a MySQL URL
(configure TEST_DATABASE_URL with a disposable MySQL test schema to run the same suite against MySQL.
The test database is wiped between tests, so NEVER point it at srams_db.
"""

import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

if sys.platform == "win32":
    os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT_RUNTIME", "1")

import pytest
from sqlalchemy import text

from app import create_app
from app.config import Config
from app.database import Database
from app.services.id_generation_service import IST

# --- Fake government directory (always reports "live" data; names are test data) -------------
STATES = [
    {"code": "27", "name": "Maharashtra"},
    {"code": "24", "name": "Gujarat"},
    {"code": "9", "name": "Uttar Pradesh"},
]
DISTRICTS = {
    "27": [{"code": "490", "name": "Pune"}],
    "24": [
        {"code": "459", "name": "Surat"},
        {"code": "446", "name": "Gandhinagar"},
    ],
    "9": [{"code": "600", "name": "Lucknow"}],
}
BODIES = {
    ("490", "MUNICIPAL_CORPORATION"): [
        {"code": "251530", "name": "Pune Municipal Corporation"},
        {"code": "251528", "name": "Pimpri Chinchwad Municipal Corporation"},
        *[
            {"code": str(251531 + i), "name": f"Pune Region Municipal Body {i}"}
            for i in range(12)
        ],
    ],
    ("490", "MUNICIPAL_COUNCIL"): [
        {"code": "251530", "name": "Pune Municipal Council"},
        {"code": "251601", "name": "Lonavala Municipal Council"},
    ],
    ("490", "NAGAR_PANCHAYAT"): [
        {"code": "251530", "name": "Pune Nagar Panchayat"},
        {"code": "251701", "name": "Dehu Nagar Panchayat"},
    ],
    ("459", "MUNICIPAL_CORPORATION"): [{"code": "300459", "name": "Surat Municipal Corporation"}],
    ("446", "MUNICIPAL_CORPORATION"): [
        {"code": "300446", "name": "Gandhinagar Municipal Corporation"}
    ],
    ("600", "MUNICIPAL_CORPORATION"): [{"code": "300600", "name": "Lucknow Municipal Corporation"}],
}


class FakeDirectory:
    def __init__(self, source="live"):
        self.source = source

    def _wrap(self, items):
        return {"items": items, "meta": {"source": self.source, "cached": False}}

    def get_states(self):
        return self._wrap(STATES)

    def get_districts(self, state_id):
        return self._wrap(DISTRICTS.get(str(state_id), []))

    def get_subdistricts(self, district_id=None, state_id=None):
        if district_id:
            return {
                "items": [{"code": "4821", "name": "Haveli", "district_code": str(district_id)}],
                "meta": {"source": self.source, "cached": False},
            }
        return self._wrap([])

    def get_body_types(self):
        return self._wrap([])

    def get_governing_bodies(self, district_id, body_type, state_id=None):
        return self._wrap(BODIES.get((str(district_id), body_type), []))


def make_payload(**overrides):
    payload = {
        "state_id": "27",
        "district_id": "490",
        "governing_body_type": "MUNICIPAL_CORPORATION",
        "governing_body_id": "251530",
        "department_name": "Pune Road Infrastructure Department",
        "department_head": "Test Officer",
        "official_email": "roads@pune-test.example.in",
        "contact_number": "020-25501000",
        "password": "Str0ng!Passw0rd",
        "confirm_password": "Str0ng!Passw0rd",
    }
    payload.update(overrides)
    return payload


@pytest.fixture()
def database():
    url = os.environ.get("TEST_DATABASE_URL")
    tmp_path = None
    if not url:
        handle, tmp_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        url = f"sqlite:///{tmp_path}"
    db = Database(url)
    db.create_all()
    from init_db import apply_incremental_migrations

    apply_incremental_migrations(db.engine)
    with db.engine.begin() as conn:  # wipe for isolation (test DB only)
        for table in (
            "assignment_activity_history",
            "notifications",
            "inspection_photographs",
            "inspection_safety_hazards",
            "inspection_damage_types",
            "inspections",
            "inspection_assignments",
            "assignment_id_counters",
            "inspection_id_counters",
            "engineer_sessions",
            "admin_sessions",
            "engineers",
            "engineer_sequence_counters",
            "revoked_auth_tokens",
            "civil_engineers",
            "administrators",
            "departments",
            "department_id_counters",
        ):
            conn.execute(text(f"DELETE FROM {table}"))
    yield db
    db.engine.dispose()
    if tmp_path and os.path.exists(tmp_path):
        os.remove(tmp_path)


class MutableClock:
    def __init__(self, moment):
        self.moment = moment

    def __call__(self):
        return self.moment


@pytest.fixture()
def clock():
    return MutableClock(datetime(2026, 12, 7, 11, 30, tzinfo=IST))


@pytest.fixture()
def app(database, clock, tmp_path):
    config = Config(inspection_upload_dir=Path(tmp_path) / "inspections")
    return create_app(config=config, database=database, directory_service=FakeDirectory(), clock=clock)


@pytest.fixture()
def client(app):
    return app.test_client()
