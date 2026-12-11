# Step 1 — Source Reconciliation and Strict TLS Verification

Date: 2026-12-11

## Source reconciliation

The confirmed active project was inspected at `<EDI_1>\SRAMS-main-final\SRAMS-main`.

The active `backend/app/config.py` is **not the older implementation**. Its `build_database_connect_args()` explicitly passes the configured `DB_SSL_CA` path as `ssl_ca`, plus `ssl_verify_cert=True` and `ssl_verify_identity=True`. It validates that the path exists and can be loaded as a CA bundle, raising a safe `RuntimeError` if the CA is missing or invalid. SQLite URLs return an empty connection-arguments map and do not require TLS. `Config.from_env()` passes the selected database URL into the builder; no local fallback was introduced.

The preserved pre-change source in `CODEX_HANDOVER/AIVEN_TLS_RECOVERY_20261211/pre_change_sources/config.py` has a different, older `{"ssl": {"ca": ...}}` implementation. The active source is the corrected version described by `TLS_RUNTIME_CONFIGURATION_REPORT.md`. No separate uploaded `config.py` file was present in the project tree for an independent file-hash comparison; a copy showing only the older dictionary form is stale relative to the active source.

The active `backend/tests/test_config_env.py` includes focused coverage for CA configuration, both verification flags, missing/invalid CA rejection, and SQLite compatibility. Source preservation copies were already present before this verification. **No source file was changed during this Step 1 run.**

The original backup directory `<EDI_1>\SRAMS-main-final\SRAMS-main-orig-backup` was confirmed to exist. It was not opened or modified; only its directory metadata was checked.

## Tests

Command, run from `backend`:

```powershell
<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q tests\test_config_env.py -W ignore::DeprecationWarning
```

Result: **12 passed, 0 failed**, exit code 0. No full regression suite was rerun.

## Read-only Aiven connection verification

The probe constructed its engine from the active `Config.from_env()` values and aborted unless the sanitized endpoint matched the expected Aiven host, port, schema and user, and the configured arguments included a CA path plus both verification flags.

- Endpoint identity: matched the expected Aiven host and port.
- `DATABASE()`: `srams_db`.
- Server version: MySQL `8.4.13`.
- Authenticated user: matched `avnadmin`.
- TLS cipher: nonempty.
- Certificate verification: enabled.
- Hostname identity verification: enabled.
- SQL executed: read-only `SELECT DATABASE(), VERSION(), CURRENT_USER()` and `SHOW STATUS LIKE 'Ssl_cipher'` only.

No full application startup, local MySQL fallback, DDL/DML, migration, foreign-key operation, OSM import, corridor backfill or test-record creation occurred.

## Remaining blockers

There are no Step 1 TLS blockers. Database changes remain out of scope and were not attempted; the prior read-only migration audit and required approval gates remain in force.
