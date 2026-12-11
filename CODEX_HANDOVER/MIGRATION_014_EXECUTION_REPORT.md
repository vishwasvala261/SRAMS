# Migration 014 Execution Report

Date: 2026-12-11

## Final status: PASS

Migration 014 alone was executed on Aiven and its resulting schema was independently verified over a new strict-TLS connection. No OSM records were imported and no other migration or database modification was run.

## Pre-execution verification

- Active project: `<EDI_1>\SRAMS-main-final\SRAMS-main`.
- Migration file: `backend/migrations/014_osm_ingestion_staging.sql`.
- Migration source SHA-256: `6025E1A80968D512476A3E013E460759798C405E6D45E8682A97B18CAA89733D`; it matched the reviewed source hash. The file was not changed.
- Backup: `<backup-directory>\srams_db_aiven_verified_20261211_080903.sql`, **119,246 bytes**, SHA-256 `35790DFF92EBEC809074C8C5F57E71CCB20384C2D8756B06C156393B10569F5E`; exact expected hash matched before execution. No new backup was created.
- Aiven strict-TLS connection: expected host/port/schema/user matched; `DATABASE()` returned `srams_db`; server was MySQL `8.4.13`; authenticated user matched `avnadmin`; TLS cipher was nonempty; both certificate and hostname verification were enabled.
- No dedicated migration account configuration was present. The controlled direct migration used the configured Aiven account. `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` and `DB_MIGRATION_ENABLED=false` were kept in the execution process; the application was not started.
- Before-state: all three target tables and all three named secondary indexes were absent. Existing table inventory was 30 tables. Exact baseline counts were `road_segments=0`, `inspection_assignments=3`, `inspections=4`. Both existing `inspections.assignment_id` FKs were recorded with `SET NULL` / `CASCADE`.
- Database default collation was `utf8mb4_unicode_ci`; server `default_collation_for_utf8mb4` was `utf8mb4_0900_ai_ci`.

## Execution

The reviewed SQL file contains exactly three `CREATE TABLE IF NOT EXISTS` statements, in order:

1. `osm_ingestion_batches` — execution succeeded.
2. `osm_ingestion_cells` — execution succeeded.
3. `osm_staged_ways` — execution succeeded.

All preconditions were rechecked in the same strict-TLS execution process immediately before the DDL. The client reported success for each statement. No other SQL migration was executed.

## After-state verification

A separate connection using the active application config and strict TLS confirmed:

- Exactly 33 base tables are present: the prior 30 plus the three expected migration tables; the table set matched that exact expected set.
- All three new tables use InnoDB and `utf8mb4_0900_ai_ci`. The migration specifies `DEFAULT CHARSET=utf8mb4` without an explicit collation, so this matches the server’s reported utf8mb4 default collation. The database-level default remains `utf8mb4_unicode_ci`.
- Column names, order, data types, nullability and defaults match migration 014 exactly:

  - `osm_ingestion_batches` (15): `batch_key VARCHAR(64) NOT NULL`, `import_batch_id VARCHAR(36) NOT NULL`, `provider VARCHAR(32) NOT NULL`, `snapshot_timestamp VARCHAR(64) NOT NULL`, `highway_filter TEXT NOT NULL`, `grid_step_deg DOUBLE NOT NULL`, `status VARCHAR(24) NOT NULL`, `total_cells INT NOT NULL`, `completed_cells INT NOT NULL`, `empty_cells INT NOT NULL`, `failed_cells INT NOT NULL`, `subdivided_cells INT NOT NULL`, `notes TEXT NULL`, `created_at DATETIME NOT NULL`, `updated_at DATETIME NOT NULL`.
  - `osm_ingestion_cells` (18): `cell_id VARCHAR(64) NOT NULL`, `batch_key VARCHAR(64) NOT NULL`, `parent_cell_id VARCHAR(64) NULL`, `depth INT NOT NULL`, `min_lon DOUBLE NOT NULL`, `min_lat DOUBLE NOT NULL`, `max_lon DOUBLE NOT NULL`, `max_lat DOUBLE NOT NULL`, `state_hint VARCHAR(128) NULL`, `status VARCHAR(24) NOT NULL`, `extracted_rows INT NOT NULL`, `valid_ways INT NOT NULL`, `duplicate_ways INT NOT NULL`, `rejected_ways INT NOT NULL`, `lifecycle_skipped INT NOT NULL`, `attempts INT NOT NULL`, `last_error TEXT NULL`, `processed_at DATETIME NULL`.
  - `osm_staged_ways` (18): `batch_key VARCHAR(64) NOT NULL`, `osm_type VARCHAR(16) NOT NULL`, `osm_id BIGINT NOT NULL`, `source_cell_id VARCHAR(64) NOT NULL`, `edit_timestamp VARCHAR(64) NULL`, `osm_version INT NULL`, `minor_version INT NULL`, `highway VARCHAR(64) NOT NULL`, `network_layer VARCHAR(24) NOT NULL`, `validation_status VARCHAR(24) NOT NULL`, `rejection_reason VARCHAR(128) NULL`, `wkt_geometry LONGTEXT NOT NULL`, `min_lon DOUBLE NOT NULL`, `min_lat DOUBLE NOT NULL`, `max_lon DOUBLE NOT NULL`, `max_lat DOUBLE NOT NULL`, `raw_tags_json LONGTEXT NOT NULL`, `promoted_at DATETIME NULL`.

- Defaults verified: batch provider `ohsome_v2`, batch status `initialized`, counters zero, cell status `pending`, staged way type `way`, staged validation status `valid`, timestamps default to `CURRENT_TIMESTAMP`, and `updated_at` also updates to `CURRENT_TIMESTAMP` on update.
- Primary and secondary indexes match exactly:
  - `osm_ingestion_batches`: `PRIMARY(batch_key)`.
  - `osm_ingestion_cells`: `PRIMARY(batch_key, cell_id)`; `ix_osm_ingestion_cells_status(batch_key, status)`.
  - `osm_staged_ways`: `PRIMARY(batch_key, osm_type, osm_id)`; `ix_osm_staged_ways_status(batch_key, validation_status, promoted_at)`; `ix_osm_staged_ways_highway(batch_key, highway)`.
- No foreign keys are defined for the staging tables in migration 014; none were added.
- Exact row counts in all three new tables are zero.
- Existing exact counts remain `road_segments=0`, `inspection_assignments=3`, `inspections=4`.
- Both existing assignment FKs and their actions remain unchanged.

## Regression checks

Command, run from `backend`:

```powershell
<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q tests\test_osm_ingestion.py tests\test_schema_bootstrap_safety.py -W ignore::DeprecationWarning
```

Result: **12 passed, 0 failed**, exit code 0. These tests use isolated SQLite/mocked staging workflows; they are not Aiven write tests. The full backend suite was not rerun.

## Warning and verification note

The first post-verification script incorrectly expected the new tables to inherit the database default collation (`utf8mb4_unicode_ci`) and returned a false verification failure. A read-only check confirmed MySQL’s `default_collation_for_utf8mb4` is `utf8mb4_0900_ai_ci`; the migration omits `COLLATE` and specifies `DEFAULT CHARSET=utf8mb4`. The post-check was corrected and rerun successfully. No DDL was repeated, and no migration execution failed or partially applied.

## Scope confirmation

- Migrations 015, 016 and 017: **not executed or modified**.
- `inspections_ibfk_1`: **not dropped**; no foreign key was changed.
- OSM imports/staged OSM records: **none**.
- Corridor backfill/road asset creation: **none**.
- `create_all()`, `init_db.py`, application startup, local MySQL fallback: **not used**.
- Existing operational records: no write statements were issued; aggregate counts were unchanged.
