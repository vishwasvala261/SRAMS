"""Tests for centralized configuration loading, env precedence, and secret safety."""

import ast
import os
from pathlib import Path

from dotenv import load_dotenv


def test_config_uses_portable_env_paths_and_explicit_external_override():
    from app import config as cfg_mod

    expected_root = Path(cfg_mod.__file__).resolve().parents[2]
    assert Path(cfg_mod.PROJECT_ROOT) == expected_root
    assert cfg_mod._LOCAL_ENV_PATH == expected_root / ".env"
    assert cfg_mod._BACKEND_ENV_PATH == expected_root / "backend" / ".env"

    configured_external = os.environ.get("SRAMS_ENV_FILE", "").strip()
    expected_external = Path(configured_external).expanduser() if configured_external else None
    assert cfg_mod.EXTERNAL_ENV_PATH == expected_external

    src = Path(cfg_mod.__file__).read_text(encoding="utf-8")
    assert "D:/SRAMS_DATA" not in src
    assert "SRAMS_ENV_FILE" in src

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


def test_env_templates_use_placeholders_and_safe_bootstrap_defaults():
    backend_dir = Path(__file__).resolve().parents[1]
    project_root = backend_dir.parent
    examples = [project_root / ".env.example", backend_dir / ".env.example"]

    for example_path in examples:
        parsed = {}
        for raw in example_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            parsed[k.strip()] = v.strip()

        for secret_key in (
            "SECRET_KEY",
            "DB_USER",
            "DB_PASSWORD",
            "DB_MIGRATION_USER",
            "DB_MIGRATION_PASSWORD",
            "LGD_NAPIX_CONSUMER_KEY",
            "LGD_NAPIX_SECRET_KEY",
            "GIS_OSM_HOSTED_API_KEY",
        ):
            assert parsed.get(secret_key, "").startswith("REPLACE_WITH_")

        assert parsed.get("SRAMS_AUTO_SCHEMA_BOOTSTRAP") == "0"
        assert parsed.get("DB_MIGRATION_ENABLED", "").lower() == "false"
        assert parsed.get("GIS_OSM_DISCOVERY_TIMEOUT_SECONDS") == "12"
        assert parsed.get("GIS_OSM_PUBLIC_OVERPASS_FALLBACK_ENABLED", "").lower() == "false"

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


def test_migration_account_separation_and_disable_toggle(monkeypatch, capsys, tmp_path):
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
    ca_file = tmp_path / "test-ca.pem"
    ca_file.write_text("test certificate bundle", encoding="ascii")
    monkeypatch.setenv("DB_SSL_CA", str(ca_file))
    monkeypatch.setattr("app.config.ssl.create_default_context", lambda **kwargs: object())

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


def test_mysql_connect_args_require_ca_and_explicit_certificate_identity_verification(
    tmp_path, monkeypatch
):
    import app.config as cfg_mod
    from sqlalchemy.engine import URL

    ca_file = tmp_path / "test-ca.pem"
    ca_file.write_text("test certificate bundle", encoding="ascii")
    monkeypatch.setenv("DB_SSL_CA", str(ca_file))
    monkeypatch.setattr(cfg_mod.ssl, "create_default_context", lambda **kwargs: object())

    args = cfg_mod.build_database_connect_args(
        URL.create("mysql+pymysql", username="test", host="db.example", database="srams_test")
    )

    assert args == {
        "ssl_ca": str(ca_file),
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }


def test_mysql_connect_args_fail_closed_when_ca_is_missing(monkeypatch):
    import pytest
    from sqlalchemy.engine import URL
    from app.config import build_database_connect_args

    monkeypatch.delenv("DB_SSL_CA", raising=False)
    url = URL.create("mysql+pymysql", username="test", host="db.example", database="srams_test")

    with pytest.raises(RuntimeError, match="DB_SSL_CA is required"):
        build_database_connect_args(url)


def test_mysql_connect_args_fail_closed_when_ca_bundle_is_invalid(tmp_path, monkeypatch):
    import ssl
    import pytest
    import app.config as cfg_mod
    from sqlalchemy.engine import URL

    ca_file = tmp_path / "invalid-ca.pem"
    ca_file.write_text("not a PEM certificate", encoding="ascii")
    monkeypatch.setenv("DB_SSL_CA", str(ca_file))

    def reject_ca(**kwargs):
        raise ssl.SSLError("invalid certificate bundle")

    monkeypatch.setattr(cfg_mod.ssl, "create_default_context", reject_ca)
    url = URL.create("mysql+pymysql", username="test", host="db.example", database="srams_test")

    with pytest.raises(RuntimeError, match="valid CA certificate bundle"):
        cfg_mod.build_database_connect_args(url)


def test_sqlite_connect_args_do_not_require_or_apply_mysql_tls(monkeypatch):
    import app.config as cfg_mod
    from sqlalchemy.engine import URL

    monkeypatch.delenv("DB_SSL_CA", raising=False)
    monkeypatch.setattr(
        cfg_mod.ssl,
        "create_default_context",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("SQLite must not build TLS context")),
    )

    assert cfg_mod.build_database_connect_args(URL.create("sqlite", database=":memory:")) == {}
