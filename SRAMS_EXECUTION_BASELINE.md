# SRAMS Execution Baseline

Date: 2026-12-11 (Asia/Kolkata)  
Scope: project recovery and environment baseline for the Pan-India master execution prompt.  
Active project: `<EDI_1>\SRAMS-main-final\SRAMS-main`.

## Project and recovery state

- Active project exists; it has no `.git` directory. Do not infer change history from Git.
- Untouched original backup: `<EDI_1>\SRAMS-main-final\SRAMS-main-orig-backup`.
- Preserved snapshots: `SRAMS-main-snapshot_20261211_030030` and `SRAMS-main-snapshot_picker_final_20261211_032700`. The earlier checkpoint reported 677/677 copied-file hashes matched.
- Current active tree compared with the original backup by SHA-256, excluding generated/cache directories (`node_modules`, `dist`, `.gradle`, `build`, `__pycache__`, `.vite`, `.pytest_cache`, `Testing storage`): 679 files vs 652; 27 additions, 54 modified files, zero deletions. The three Aiven audit reports are among the additions. All active changes must be preserved.
- `CODEX_HANDOFF.md` was absent at the time of inspection. Existing implementation and handover reports are retained, including `SRAMS_FINAL_IMPLEMENTATION_REPORT.md`, `CODEX_HANDOVER/00_CODEX_MASTER_HANDOVER.md` through `08_ENVIRONMENT_RECOVERY_REPORT.md`, and the three live Aiven audit reports.
- The compatibility change in `backend/app/services/road_lookup_service.py` using `road_segment_load_options(session)` remains in place; its earlier Python compilation result is recorded in the handover.

## Environment and configuration

- Python: `3.14.3`, from `<EDI_1>\tmp_yolo_venv\Scripts\python.exe`.
- External environment file exists at `<EDI_1>\env\.env`; backend loader reads the external file when `backend/.env` is absent. Database secret values are not included here.
- `DB_SSL_CA` points to `<EDI_1>\certificates\ca.pem`. The CA was copied from the user-provided `provider-ca.pem` and hash-verified in the preceding checkpoint.
- Current runtime configuration resolves to the Aiven endpoint and `srams_db`. `DB_MIGRATION_ENABLED=false`.
- `SRAMS_AUTO_SCHEMA_BOOTSTRAP` is not set in `.env` or the current process environment. `backend/run.py` defaults it to `1`; set it explicitly to `0` in every backend launch process. The migration flag does not disable the runner's separate bootstrap path.
- No local MySQL database connection was attempted. The application loader retains `127.0.0.1` fallback behavior if its DB environment is missing; future runtime launches must verify the resolved host before use. Test settings may intentionally use SQLite. OSM staging accepts a separate CLI URL and creates tables in that supplied staging store; do not point it at Aiven.

## Prior verified checkpoints

- Aiven TLS connection, database identity, and read-only inspection succeeded.
- Previous Aiven reports are [`SRAMS_AIVEN_SCHEMA_AUDIT.md`](SRAMS_AIVEN_SCHEMA_AUDIT.md), [`SRAMS_AIVEN_MIGRATION_GAP_REPORT.md`](SRAMS_AIVEN_MIGRATION_GAP_REPORT.md), and [`SRAMS_AIVEN_DATA_INVENTORY.md`](SRAMS_AIVEN_DATA_INVENTORY.md).
- Current revalidation is captured separately in `SRAMS_AIVEN_CURRENT_BASELINE.md`.
- No Aiven migrations, corridor backfill, data imports, or database writes have been performed.

## Operations and evidence

- Inspected active project, snapshots, original-backup comparison, handover reports, Python runtime, backend configuration loading, DB engine creation paths, GIS frontend/backend modules, Android/Kotlin entry points, and Aiven connection configuration.
- SHA-256 inventory comparison against untouched backup returned 27 additions, 54 modified files, and zero deletions (generated/cache directories excluded).
- Secrets, passwords, CA bytes, and customer record values were not written to this baseline.

## Blockers and next deterministic action

- Live Aiven contains no road network. GIS features depending on road data remain data-blocked.
- Migration 016 is separately approval-gated. Aiven migration/write work requires a verified full backup and fresh preflight; no migration/backfill is authorized by this baseline.
- Before backend startup, set `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0`; keep `DB_MIGRATION_ENABLED=false`.
- Continue with `SRAMS_AIVEN_CURRENT_BASELINE.md`, `SRAMS_GIS_INTEGRATION_MATRIX.md`, then the Pan-India architecture, source strategy, and API contract. Continue independent code work only where live schema changes and data imports are not required.
