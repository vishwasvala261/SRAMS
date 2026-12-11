"""Tests for centralized configuration loading, env precedence, and secret safety."""

import ast
import os
from pathlib import Path

from dotenv import load_dotenv


def test_config_points_to_external_env_and_loads_with_override_false():
    from app import config as cfg_mod

    expected = Path(r"<EDI_1>\env\.env")
    assert cfg_mod.EXTERNAL_ENV_PATH == expected

    src = Path(cfg_mod.__file__).read_text(encoding="utf-8")
    assert 'load_dotenv(dotenv_path=Path(r"D:\\Siddhant_SY_VIT\\EDI_1\\env\\.env"), override=False)' in src


def test_process_env_takes_precedence_over_dotenv(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DB_HOST=10.99.99.99\nDB_NAME=from_dotenv_db\nDB_PORT=3307\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("DB_HOST", "127.0.0.1")
    monkeypatch.delenv("DB_NAME", raising=False)
    monkeypatch.delenv("DB_PORT", raising=False)

    load_dotenv(dotenv_path=env_file, override=False)

    assert os.environ["DB_HOST"] == "127.0.0.1"
    assert os.environ["DB_NAME"] == "from_dotenv_db"
    assert os.environ["DB_PORT"] == "3307"


def test_config_imports_before_database_initialization_across_entrypoints():
    backend_dir = Path(__file__).resolve().parents[1]

    for rel in ("app/__init__.py", "init_db.py", "run.py"):
        tree = ast.parse((backend_dir / rel).read_text(encoding="utf-8"))
        import_names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                import_names.append((node.lineno, node.module))

        # Both entry points must import config / app before database initialization modules.
        if rel == "app/__init__.py":
            cfg_line = next(ln for ln, mod in import_names if mod == "config")
            db_line = next(ln for ln, mod in import_names if mod == "database")
            assert cfg_line < db_line
        elif rel == "init_db.py":
            cfg_line = next(ln for ln, mod in import_names if mod == "app.config")
            db_line = next(ln for ln, mod in import_names if mod == "app.database")
            assert cfg_line < db_line
        elif rel == "run.py":
            app_line = next(ln for ln, mod in import_names if mod == "app")
            init_line = next(ln for ln, mod in import_names if mod == "init_db")
            assert app_line < init_line


def test_backend_env_example_keeps_secret_variables_blank():
    backend_dir = Path(__file__).resolve().parents[1]
    example = (backend_dir / ".env.example").read_text(encoding="utf-8")
    parsed = {}
    for raw in example.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        parsed[k.strip()] = v.strip()

    for secret_key in (
        "DB_USER",
        "DB_PASSWORD",
        "DB_MIGRATION_USER",
        "DB_MIGRATION_PASSWORD",
        "LGD_NAPIX_BASE_URL",
        "LGD_NAPIX_CONSUMER_KEY",
        "LGD_NAPIX_SECRET_KEY",
    ):
        assert parsed.get(secret_key) == ""
    assert parsed.get("GIS_OSM_HOSTED_API_KEY") == "your_overpass_ch_api_key_here"
    assert parsed.get("GIS_OSM_DISCOVERY_TIMEOUT_SECONDS") == "12"
    assert parsed.get("GIS_OSM_PUBLIC_OVERPASS_FALLBACK_ENABLED") == "false"


def test_hosted_osm_provider_is_opt_in_and_public_fallback_is_disabled_by_default(monkeypatch):
    from app.config import Config

    monkeypatch.delenv("GIS_OSM_HOSTED_API_KEY", raising=False)
    monkeypatch.delenv("GIS_OSM_PUBLIC_OVERPASS_FALLBACK_ENABLED", raising=False)
    config = Config.from_env()
    assert config.gis_osm_hosted_api_key == ""
    assert config.gis_osm_public_fallback_enabled is False

    monkeypatch.setenv("GIS_OSM_HOSTED_API_KEY", "test-key")
    monkeypatch.setenv("GIS_OSM_PUBLIC_OVERPASS_FALLBACK_ENABLED", "true")
    enabled = Config.from_env()
    assert enabled.gis_osm_hosted_api_key == "test-key"
    assert enabled.gis_osm_public_fallback_enabled is True


def test_migration_account_separation_and_disable_toggle(monkeypatch, capsys):
    from app.config import Config, build_database_url, build_migration_database_url
    from app.gis import cli

    monkeypatch.setenv("DB_HOST", "127.0.0.1")
    monkeypatch.setenv("DB_PORT", "3306")
    monkeypatch.setenv("DB_NAME", "srams_db")
    monkeypatch.setenv("DB_USER", "srams_app")
    monkeypatch.setenv("DB_PASSWORD", "app_pass")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DB_MIGRATION_URL", raising=False)
    monkeypatch.setenv("DB_MIGRATION_USER", "srams_migrator")
    monkeypatch.setenv("DB_MIGRATION_PASSWORD", "mig_pass")
    monkeypatch.delenv("DB_MIGRATION_ENABLED", raising=False)

    app_url = build_database_url()
    mig_url = build_migration_database_url()
    assert app_url is not None and app_url.username == "srams_app"
    assert mig_url is not None and mig_url.username == "srams_migrator"
    assert mig_url.host == "127.0.0.1" and mig_url.database == "srams_db"

    cfg = Config.from_env()
    assert cfg.database_url.username == "srams_app"
    assert cfg.migration_database_url.username == "srams_migrator"

    monkeypatch.setenv("DB_MIGRATION_ENABLED", "false")
    assert build_migration_database_url() is None
    assert build_database_url().username == "srams_app"

    rc = cli.main(["verify-mysql-tablespace", "--use-migrator"])
    assert rc == 2
    err_out = capsys.readouterr().err
    assert "mig_pass" not in err_out
    assert "app_pass" not in err_out


def test_verify_mysql_connectivity_never_leaks_credentials():
    import json
    from sqlalchemy.engine import URL
    from init_db import verify_mysql_connectivity

    secret_url = URL.create(
        drivername="mysql+pymysql",
        username="secret_audit_user",
        password="SuperSecretPassword$123",
        host="127.0.0.1",
        port=1,  # closed port -> triggers connection failure
        database="srams_db",
    )
    res = verify_mysql_connectivity(secret_url)
    serialized = json.dumps(res)
    assert res["configured"] is True
    assert res["connected"] is False
    assert "secret_audit_user" not in serialized
    assert "SuperSecretPassword" not in serialized


def test_windows_application_control_compatible_fallbacks():
    import sys
    from app.gis import pbf_reader
    from sqlalchemy.util import _has_cy

    if sys.platform == "win32":
        assert os.environ.get("DISABLE_SQLALCHEMY_CEXT_RUNTIME") == "1"
        assert _has_cy.HAS_CYEXTENSION is False
        assert pbf_reader.HAS_PYOSMIUM is False
