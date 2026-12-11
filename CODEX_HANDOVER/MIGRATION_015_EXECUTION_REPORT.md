# Migration 015 Execution Report

Date: 2026-12-11 (Asia/Kolkata)

## Final status: PASS

Corrected migration 015 alone was executed against Aiven `srams_db`. The new schema was verified on a separate strict-TLS connection against the active migration SQL. Migration 014 remained intact. No corridor records or road-segment links were created.

## Source and backup verification

- Active project: `<EDI_1>\SRAMS-main-final\SRAMS-main`.
- Migration source: `backend/migrations/015_road_corridors.sql`.
- SHA-256: `E9213EAB86534501110304FE5E8E6FD6788BF051FCC172567C69BE6B534EAA59`.
- The source uses `utf8mb4_0900_ai_ci` for `road_corridors` and the new `road_segments.road_id`, matching the live parent identifier collation. No source or application file was changed during execution.
- Verified backup: `<backup-directory>\srams_db_aiven_verified_20261211_080903.sql`.
- Backup size: **119,246 bytes**. SHA-256 matched the required `35790DFF92EBEC809074C8C5F57E71CCB20384C2D8756B06C156393B10569F5E` immediately before execution. No additional backup was created.

## Aiven identity and strict TLS

The selected configuration resolved to host `mysql-22f1fd88-srams.b.aivencloud.com`, port `28296`, database `srams_db`, account `avnadmin`. The live session confirmed `DATABASE() = srams_db`, authenticated account `avnadmin`, server version `8.4.13`, and a nonempty TLS cipher (`TLS_AES_256_GCM_SHA384`). The configured CA was readable and both certificate and hostname verification were enabled.

No dedicated migration account was configured; the controlled migration used `avnadmin`. `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` was set for the execution process. The application was not started.

## Before state

- **33 base tables**.
- `road_corridors`, `road_segments.road_id`, `ix_road_segments_road_id`, and `fk_road_segments_road_corridor` were all absent; no partial 015 objects were found.
- `road_segments.segment_id`: `VARCHAR(36) NOT NULL`, `utf8mb4`, `utf8mb4_0900_ai_ci`.
- `admin_regions.region_id`: `VARCHAR(36) NOT NULL`, `utf8mb4`, `utf8mb4_0900_ai_ci`.
- Counts: `road_segments=0`, `road_corridors=absent`, `inspection_assignments=3`, `inspections=4`.
- The two existing `inspections.assignment_id` foreign keys were `fk_inspections_assignment_id` and `inspections_ibfk_1`; both referenced `inspection_assignments.assignment_id` with `ON DELETE SET NULL ON UPDATE CASCADE`.
- Migration 014 staging tables were present: `osm_ingestion_batches` (15 columns), `osm_ingestion_cells` (18), and `osm_staged_ways` (18). Their InnoDB engine, `utf8mb4_0900_ai_ci` collation, indexes, and zero row counts were verified.

## Execution result

The reviewed migration file contains one `CREATE TABLE IF NOT EXISTS` and conditional additions for the segment column, index, and FK. Its 16 executable statements all completed successfully in order. No other migration or SQL file was executed.

## After state and schema verification

A separate connection using the active application configuration and strict TLS confirmed **34 base tables**: the prior 33 plus `road_corridors`.

`road_corridors` is InnoDB with table collation `utf8mb4_0900_ai_ci`. All 22 columns, their order, type, nullability, relevant defaults, and geometry SRID matched the migration:

| Column(s) | Definition |
|---|---|
| `road_id` | `VARCHAR(36) NOT NULL`, `utf8mb4_0900_ai_ci`, primary key |
| `road_code` | `VARCHAR(64) NOT NULL`, unique |
| `road_name`, `road_name_mr`, `road_name_gu` | `VARCHAR(255) NULL` |
| `region_id`, `country_region_id`, `state_region_id`, `district_region_id`, `subdistrict_region_id`, `municipality_region_id` | `VARCHAR(36) NULL`, `utf8mb4_0900_ai_ci` |
| `source_system` | `VARCHAR(32) NOT NULL DEFAULT 'osm'` |
| `external_road_id` | `VARCHAR(128) NULL` |
| `road_type` | `VARCHAR(64) NULL` |
| `geometry` | `GEOMETRY NULL`, SRID 4326 |
| `min_lon`, `min_lat`, `max_lon`, `max_lat` | `DOUBLE NULL` |
| `active` | `TINYINT(1) NOT NULL DEFAULT 1` |
| `created_at`, `updated_at` | `DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP`; `updated_at` also has `ON UPDATE CURRENT_TIMESTAMP` |

`road_segments.road_id` is `VARCHAR(36) NULL`, `utf8mb4`, `utf8mb4_0900_ai_ci`, immediately after `segment_id`.

Verified indexes:

- `road_corridors`: `PRIMARY(road_id)`, `uq_road_corridors_road_code(road_code)`, `uq_road_corridors_source_ext(source_system, external_road_id)`, `ix_road_corridors_road_name(road_name)`, `ix_road_corridors_road_type(road_type)`, `ix_road_corridors_region(region_id)`, `ix_road_corridors_state(state_region_id)`, `ix_road_corridors_district(district_region_id)`, `ix_road_corridors_municipality(municipality_region_id)`, `ix_road_corridors_active(active)`, and `ix_road_corridors_bbox(min_lon, max_lon, min_lat, max_lat)`.
- MySQL also created supporting FK indexes `fk_road_corridors_country(country_region_id)` and `fk_road_corridors_subdistrict(subdistrict_region_id)`. These are expected supporting indexes for the corresponding foreign keys.
- `road_segments`: `ix_road_segments_road_id(road_id)`.

Verified new foreign keys, each with `ON DELETE SET NULL ON UPDATE CASCADE`:

- `fk_road_corridors_region`: `road_corridors.region_id` → `admin_regions.region_id`.
- `fk_road_corridors_country`: `country_region_id` → `admin_regions.region_id`.
- `fk_road_corridors_state`: `state_region_id` → `admin_regions.region_id`.
- `fk_road_corridors_district`: `district_region_id` → `admin_regions.region_id`.
- `fk_road_corridors_subdistrict`: `subdistrict_region_id` → `admin_regions.region_id`.
- `fk_road_corridors_municipality`: `municipality_region_id` → `admin_regions.region_id`.
- `fk_road_segments_road_corridor`: `road_segments.road_id` → `road_corridors.road_id`.

The two existing `inspections.assignment_id` foreign keys and their targets/actions remained unchanged. All three 014 staging tables retained their column counts, engine, collation, indexes, and zero rows.

| Table | Before | After |
|---|---:|---:|
| `road_corridors` | absent | 0 |
| `road_segments` | 0 | 0 |
| `inspection_assignments` | 3 | 3 |
| `inspections` | 4 | 4 |
| `osm_ingestion_batches` | 0 | 0 |
| `osm_ingestion_cells` | 0 | 0 |
| `osm_staged_ways` | 0 | 0 |

## Regression checks

Run from `backend` with the configured Python environment and temporary files directed to `%TEMP%\srams-test-tmp\migration015`:

```powershell
<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q tests\test_road_corridors.py tests\test_gis_pipeline.py tests\test_gis_api.py tests\test_schema_bootstrap_safety.py -W ignore::DeprecationWarning
```

Result: **31 passed, 0 failed, 0 skipped**, exit code 0. Tests used isolated SQLite fixtures; they did not verify live application workflows against Aiven.

## Verification notes and scope boundary

- Two initial post-check assertions were caused by verifier assumptions: it omitted MySQL-created FK-support indexes, and one timestamp comparison used mismatched letter casing. The verifier was corrected and the complete fresh strict-TLS post-check passed. No migration statement was repeated, and no SQL statement failed.
- Migrations 016 and 017 were not executed or modified.
- `inspections_ibfk_1` and all existing foreign keys were not dropped or altered.
- No corridor backfill, OSM import, road asset creation, or operational data write occurred.
- `create_all()`, `init_db.py`, local MySQL fallback, and full application startup were not used.
- No claim of live application integration or workflow functionality is made.