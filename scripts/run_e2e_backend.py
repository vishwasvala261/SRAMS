"""Run SRAMS against a throwaway SQLite database for browser E2E only."""
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
os.environ["SRAMS_AUTO_SCHEMA_BOOTSTRAP"] = "1"  # explicit bootstrap for this disposable SQLite process only
os.environ["DB_MIGRATION_ENABLED"] = "false"
os.environ["DISABLE_SQLALCHEMY_CEXT_RUNTIME"] = "1"

from app import create_app
from app.config import Config


class E2EDirectory:
    def _wrap(self, items):
        return {"items": items, "meta": {"source": "isolated_test_fixture", "cached": False}}

    def get_states(self):
        return self._wrap([{"code": "27", "name": "Maharashtra"}])

    def get_districts(self, state_id):
        return self._wrap([{"code": "490", "name": "Pune"}] if str(state_id) == "27" else [])

    def get_governing_bodies(self, district_id, body_type, state_id=None):
        rows = [{"code": "251530", "name": "Pune Municipal Corporation"}]
        return self._wrap(rows if str(district_id) == "490" and body_type == "MUNICIPAL_CORPORATION" else [])

    def get_subdistricts(self, district_id=None, state_id=None):
        return self._wrap([])

    def get_body_types(self):
        return self._wrap([])


test_root = Path(
    os.environ.get("SRAMS_TEST_TMP", str(Path(tempfile.gettempdir()) / "srams-test-tmp"))
).expanduser().resolve()
db_path = Path(os.environ.get("SRAMS_E2E_DB_PATH", str(test_root / "e2e.sqlite"))).expanduser().resolve()
try:
    if os.path.commonpath([str(test_root), str(db_path)]) != str(test_root):
        raise RuntimeError("E2E database path must remain under the isolated test directory.")
except ValueError as exc:
    raise RuntimeError("E2E database path must remain under the isolated test directory.") from exc
db_path.parent.mkdir(parents=True, exist_ok=True)
config = Config(
    database_url=f"sqlite:///{db_path.as_posix()}",
    database_connect_args={},
    migration_database_url=None,
    secret_key="phase3c1-isolated-test-secret",
    auth_secret_key="phase3c1-isolated-test-auth-secret",
    allow_public_department_registration=True,
    rate_limit_enabled=False,
    gis_data_dir=str(db_path.parent),
    gis_privacy_storage_dir=str(db_path.parent / "uploads"),
    inspection_upload_dir=str(db_path.parent / "inspections"),
)
app = create_app(config=config, directory_service=E2EDirectory())
db = app.extensions["srams"]["database"]
if not str(db.engine.url).startswith("sqlite:"):
    raise RuntimeError("Refusing to start E2E server with a non-SQLite database")
db.create_all()
print("SRAMS E2E backend using disposable SQLite only")
app.run(host="127.0.0.1", port=5000, threaded=True, use_reloader=False)
