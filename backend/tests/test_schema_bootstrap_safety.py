from types import SimpleNamespace

from sqlalchemy import inspect


def test_database_create_all_is_blocked_when_bootstrap_disabled(tmp_path, monkeypatch):
    from app.database import Database

    monkeypatch.setenv("SRAMS_AUTO_SCHEMA_BOOTSTRAP", "0")
    db_file = tmp_path / "must_not_be_created.sqlite"
    db = Database(f"sqlite:///{db_file.as_posix()}")
    try:
        try:
            db.create_all()
        except RuntimeError as exc:
            assert "SRAMS_AUTO_SCHEMA_BOOTSTRAP is disabled" in str(exc)
        else:
            raise AssertionError("create_all should be blocked while bootstrap is disabled")
        assert not db_file.exists()
    finally:
        db.engine.dispose()


def test_osm_staging_schema_initialization_is_blocked_when_bootstrap_disabled(
    tmp_path, monkeypatch
):
    from app.gis.osm_ingestion.staging import StagingStore

    monkeypatch.setenv("SRAMS_AUTO_SCHEMA_BOOTSTRAP", "0")
    db_file = tmp_path / "staging_must_not_be_created.sqlite"
    try:
        StagingStore(f"sqlite:///{db_file.as_posix()}")
    except RuntimeError as exc:
        assert "SRAMS_AUTO_SCHEMA_BOOTSTRAP is disabled" in str(exc)
    else:
        raise AssertionError("staging schema initialization should be blocked")
    assert not db_file.exists()


def test_direct_init_db_entry_respects_disabled_bootstrap_without_resolving_db(monkeypatch, capsys):
    import init_db

    monkeypatch.setenv("SRAMS_AUTO_SCHEMA_BOOTSTRAP", "0")
    monkeypatch.setattr(
        init_db,
        "build_database_url",
        lambda: (_ for _ in ()).throw(AssertionError("database configuration must not be read")),
    )
    assert init_db.main(["--confirm-schema-bootstrap"]) == 3
    assert "No database connection or schema operation was attempted" in capsys.readouterr().out


def test_flask_runner_skips_bootstrap_when_disabled(monkeypatch):
    monkeypatch.setenv("SRAMS_AUTO_SCHEMA_BOOTSTRAP", "false")
    import run

    monkeypatch.setattr(
        run,
        "ensure_mysql_database_and_tables",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("schema initializer must not be called")
        ),
    )
    run._bootstrap_schema_if_configured()


def test_init_db_requires_confirmation_before_schema_bootstrap(monkeypatch, capsys):
    import init_db

    monkeypatch.setenv("SRAMS_AUTO_SCHEMA_BOOTSTRAP", "1")
    assert init_db.main([]) == 3
    assert "--confirm-schema-bootstrap" in capsys.readouterr().out


def test_gis_status_does_not_create_tables(tmp_path, monkeypatch, capsys):
    from app.config import Config
    from app.database import Database
    from app.gis import cli

    db_file = tmp_path / "status.sqlite"
    monkeypatch.setenv("SRAMS_AUTO_SCHEMA_BOOTSTRAP", "0")
    cfg = SimpleNamespace(
        database_url=f"sqlite:///{db_file.as_posix()}",
        migration_database_url=None,
        gis_data_dir=str(tmp_path / "gis"),
        gis_max_segment_length_m=100.0,
        gis_mysql_data_directory=None,
    )
    monkeypatch.setattr(Config, "from_env", classmethod(lambda cls: cfg))
    assert cli.main(["status"]) == 0
    assert '"schema_ready": false' in capsys.readouterr().out
    db = Database(cfg.database_url)
    try:
        assert inspect(db.engine).get_table_names() == []
    finally:
        db.engine.dispose()


def test_explicit_migration_command_remains_callable_when_bootstrap_disabled(
    tmp_path, monkeypatch, capsys
):
    from app.config import Config
    from app.gis import cli

    monkeypatch.setenv("SRAMS_AUTO_SCHEMA_BOOTSTRAP", "0")
    cfg = SimpleNamespace(
        database_url=None,
        migration_database_url=None,
        gis_data_dir=str(tmp_path / "gis"),
        gis_max_segment_length_m=100.0,
        gis_mysql_data_directory=None,
    )
    monkeypatch.setattr(Config, "from_env", classmethod(lambda cls: cfg))
    called = []

    def fake_migration(db, data_directory=None):
        called.append((db.engine.url.database, data_directory))
        return {"status": "explicit-call-preserved"}

    monkeypatch.setattr(cli, "apply_gis_mysql_migrations", fake_migration)
    url = f"sqlite:///{(tmp_path / 'explicit.sqlite').as_posix()}"
    assert cli.main(["migrate-mysql", "--db-url", url]) == 0
    assert len(called) == 1
    assert called[0][0].endswith("explicit.sqlite")
    assert called[0][1] is None
    assert "explicit-call-preserved" in capsys.readouterr().out


def test_app_factory_initializes_without_bootstrapping_schema(monkeypatch):
    from app import create_app
    from app.database import Database

    monkeypatch.setenv("SRAMS_AUTO_SCHEMA_BOOTSTRAP", "0")
    db = Database("sqlite:///:memory:")
    app = create_app(database=db)
    assert app.test_client().get("/api/locations/health").status_code == 200
    assert inspect(db.engine).get_table_names() == []
    db.engine.dispose()
