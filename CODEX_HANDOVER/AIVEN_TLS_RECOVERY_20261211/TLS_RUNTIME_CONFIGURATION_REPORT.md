# TLS Runtime Configuration Report — 2026-12-11

## Change made

`backend/app/config.py` now builds MySQL connection arguments using PyMySQL’s direct options:

- `ssl_ca=<configured DB_SSL_CA path>`
- `ssl_verify_cert=True`
- `ssl_verify_identity=True`

The builder first validates that the CA path exists and can be loaded as a PEM CA bundle. Missing, unreadable or invalid CA configuration raises a clear `RuntimeError` before an engine connection is attempted. SQLite URLs continue to receive `{}` and do not require or initialize TLS. Existing SQLAlchemy pooling and other connection settings remain unchanged. No local fallback was introduced.

The existing `backend/app/config.py` and `backend/tests/test_config_env.py` were copied before edits into `pre_change_sources/`; SHA-256 checks matched at copy time.

## Focused tests

Command: `<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q tests\test_config_env.py -W ignore::DeprecationWarning` from `backend`.

Result: **12 passed, 0 failed**, exit 0. The added cases cover explicit CA + both verification flags, missing CA failure, invalid CA failure, and SQLite compatibility. The prior complete suite (205 collected) was not repeated.

## Verification boundary

The correct strict TLS configuration was then exercised by a read-only connection probe. It connected successfully and verified schema, database user, server version and nonempty TLS cipher. No application startup or database write was used for that probe.
