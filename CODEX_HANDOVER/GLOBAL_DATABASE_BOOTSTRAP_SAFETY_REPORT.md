# Global Database Bootstrap Safety Report

Date: 2026-12-11 (Asia/Kolkata)

## Outcome

**Source safety correction complete. No live database work was performed.** `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` now blocks implicit table creation and incremental initialization across the standard backend startup, direct bootstrap entry point, GIS ORM initialization, and OSM staging initialization. GIS `status` now inspects existing tables without creating them. Explicit migration commands remain available and log warnings when applying or rolling back schema changes.

No Aiven or local MySQL connection was opened. No live SQL, migration, backfill, import, backup, restore, `.env` change, or source reset was performed. Tests used only temporary SQLite paths or mocked migration calls.

## Entry points and initialization paths inspected

| Path | Behavior after correction |
| --- | --- |
| `backend/run.py` | Uses the shared bootstrap setting. False values `0`, `false`, and `no` skip startup bootstrap before DB URL resolution. |
| `backend/init_db.py` direct `main()` | Returns without resolving the DB URL or connecting when bootstrap is disabled. When enabled, requires `--confirm-schema-bootstrap` and describes the schema effects before proceeding. |
| `ensure_mysql_database_and_tables()` | Guarded at function entry, before database creation, `create_all()`, or incremental DDL. |
| `apply_incremental_migrations()` | Guarded at function entry, so direct callers cannot bypass the disabled setting. |
| `Database.create_all()` | Central guard covers GIS import paths and other users of this ORM helper. |
| `backend/app/gis/cli.py status` | Removed `db.create_all()`. It reports missing required GIS tables and returns without writes; otherwise reports coverage from existing tables. |
| GIS `import-india` and `import-region` | These explicit data-import commands still work when schema bootstrap is enabled and emit a warning that they may create schema and write road data. Calls to `Database.create_all()` are blocked when bootstrap is disabled. |
| GIS `migrate-mysql`, `migrate-roles`, `migrate-maintenance`, `enrich-road-metadata` | Explicit migration/rollback commands remain available; apply/rollback paths emit warnings. These are deliberate operations and are not automatic startup bootstrap. No migration was invoked against a database. |
| OSM `StagingStore` | Its `metadata.create_all()` is guarded before engine creation. Commands needing new staging schema fail clearly when bootstrap is disabled. |
| `backend/app/__init__.py` app factory | Constructs services/engine but does not call `create_all()`; normal factory construction remains functional without schema creation. |

Remaining schema creation sites found by source search are `Database.create_all()`, `StagingBase.metadata.create_all()`, and the importer calls to `Database.create_all()`. All are now behind the shared guard. Explicit migration helpers remain callable by direct Python code; operators should invoke them only through the reviewed, deliberate migration process. The environment flag is a bootstrap guard, not an authorization system for arbitrary Python or SQL.

## Files changed

- `backend/app/schema_safety.py` — shared parser for the bootstrap flag and a consistent blocking error.
- `backend/app/database.py` — guards the shared ORM `create_all()` boundary.
- `backend/init_db.py` — guards initialization and incremental DDL; direct CLI requires a confirmation option when enabled and exits before DB resolution when disabled.
- `backend/run.py` — uses the shared flag parser for startup behavior.
- `backend/app/gis/cli.py` — makes `status` read-only and logs explicit import/migration/rollback operations.
- `backend/app/gis/osm_ingestion/staging.py` — guards staging-table creation.
- `backend/tests/test_schema_bootstrap_safety.py` — adds isolated tests for guard and entry-point behavior.
- `CODEX_HANDOVER/GLOBAL_DATABASE_BOOTSTRAP_SAFETY_REPORT.md` — this report.

Pre-change copies were retained under `CODEX_HANDOVER/migration_drafts/` before editing: `init_db.py.before_global_bootstrap_safety`, `run.py.before_global_bootstrap_safety`, `cli.py.before_global_bootstrap_safety`, `importer.py.before_global_bootstrap_safety`, `staging.py.before_global_bootstrap_safety`, `osm_ingestion_cli.py.before_global_bootstrap_safety`, and `test_config_env.py.before_global_bootstrap_safety`. Their presence was checked after testing.

## Test evidence

Command executed from `backend/`:

```powershell
$env:TEMP='<EDI_1>\tmp_pytest_temp'
$env:TMP=$env:TEMP
& '<EDI_1>\tmp_yolo_venv\Scripts\python.exe' -m pytest -q tests\test_schema_bootstrap_safety.py tests\test_config_env.py::test_config_imports_before_database_initialization_across_entrypoints
```

Result: **9 passed**.

Coverage includes:

- `Database.create_all()` blocked with bootstrap disabled; its SQLite file/table schema was not created.
- OSM staging schema initialization blocked before creating a SQLite file.
- Direct `init_db.main()` exits while disabled before DB URL resolution; enabling bootstrap without its acknowledgement also exits.
- Flask runner skips its initializer when disabled.
- GIS `status` reports missing schema and leaves a temporary SQLite database with zero tables.
- Explicit GIS migration CLI dispatch remains callable with bootstrap disabled; the migration function was mocked, so no migration SQL was run.
- App factory initializes and serves the location health route without creating schema.
- Existing entry-point import-order contract still passes.

The full backend suite was not run. No test attempted Aiven or local MySQL connectivity. The isolated SQLite tests execute only against pytest temporary paths on D:.

## Operational notes and limits

- `SRAMS_AUTO_SCHEMA_BOOTSTRAP` retains the existing default of enabled (`1`) for compatibility. Set it explicitly to `0` (or `false`/`no`) for read-only startup; the flag is loaded from the process environment/configuration as before.
- Direct `python init_db.py` now needs `--confirm-schema-bootstrap` when enabled. This confirmation is an explicit operator acknowledgement, not approval to target any specific live database.
- `gis status` remains a database read operation when the schema exists; it only avoids DDL. This report's tests used SQLite and did not connect to MySQL.
- Explicit migration helper functions and explicit migration CLI commands still have schema-changing capability by design. They are not invoked automatically by app startup. Continue to use the approved backup, preflight, and authorization sequence before running them.
- This change does not authorize or perform the backup, restore test, migrations 014–017, corridor backfill, GIS imports, or application integration.

**Status:** Source guard correction = **COMPLETE**. Focused tests = **PASS (9/9)**. Live database state = **untouched and unverified by this task**. Migration deployment remains **NO-GO pending backup, fresh preflight, and applicable approvals**.
