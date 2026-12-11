# Migration 017 Assessment and Execution Report

Date: 2026-12-11 (Asia/Kolkata)

## Final status: PASS

Migration 017 was assessed as necessary and compatible, then executed on Aiven `srams_db`. Its two `ALTER TABLE` statements succeeded individually. Fresh strict-TLS verification confirmed the expected schema and unchanged operational data. No migration 018 or Phase 3A integration work was performed.

## Migration source and application need

- SQL source: `backend/migrations/017_manual_pin_and_actual_gps.sql`.
- SHA-256: `F176A08437350EA666EF71B954DB3E62439DA7C243EF8D65E1427549D1846298`.
- The file was not modified. Its header says draft-only and requires separate approval; this execution followed the user's explicit instruction authorizing 017 if the safety checks passed.
- **Application need confirmed:** `AdminScheduleInspection.jsx` sends a null `road_id` for a confirmed unmatched map pin. `AssignmentService` stores null for the road key and normalized road key for an unmatched assignment. The ORM already marks those two fields nullable, while the live database had both `NOT NULL`; this prevented the manual-pin flow from persisting as designed.
- `Inspection` already models seven actual GPS/location-review fields. `InspectionService` reads and persists them and computes assigned-versus-actual distance and review status. These fields were absent from the live `inspections` schema, so the database did not match the model/service contract.
- The unique `uq_assignments_active_road_key` index is retained. MySQL permits multiple `NULL` entries in a unique index, which supports unmatched assignments without weakening uniqueness for active matched roads.

## SQL change and risk assessment

The migration contains two `ALTER TABLE` statements:

1. Changes `inspection_assignments.road_id` and `normalized_road_id` from `VARCHAR(64) NOT NULL` to nullable `VARCHAR(64)`. The live columns were `utf8mb4_0900_ai_ci`; the target table default is the same. Existing values were non-null for all three rows. No FK references either field, and the existing active-road unique index is unchanged.
2. Adds seven nullable columns to `inspections`: four `DOUBLE` values, one `DATETIME`, and two `VARCHAR(24)` status/source fields.

The SQL has no `DROP`, `DELETE`, `UPDATE`, `INSERT`, or existing-constraint replacement. It adds no table, index, or foreign key. MySQL DDL is implicitly committed, so each `ALTER TABLE` was run separately and verified before continuing.

## Backup and connection verification

- Existing required backup was readable and its SHA-256 matched `35790DFF92EBEC809074C8C5F57E71CCB20384C2D8756B06C156393B10569F5E`.
- A fresh pre-017 backup was created at `<backup-directory>\srams_db_aiven_pre017_20261211_100924.sql`.
- Fresh backup size: **128,361 bytes**; SHA-256: `2DA17A03D4A19458B8DC86DF146F1D09575F68888F81BB4B1A4150160E476695`.
- `mysqldump` exited 0. The dump file exists, is nonempty/readable, and its header was checked. The backup used TLS `VERIFY_IDENTITY` and the configured CA. A temporary client option file was restricted to the current Windows account, used without placing the password in the command line, and removed after the dump.
- Configured endpoint: `mysql-22f1fd88-srams.b.aivencloud.com:28296`, database `srams_db`, account `avnadmin`. No dedicated migration account was configured.
- Read-only sessions immediately before and after the migration confirmed `DATABASE() = srams_db`, authenticated account `avnadmin`, MySQL `8.4.13`, a nonempty cipher (`TLS_AES_256_GCM_SHA384`), and active certificate and hostname verification.
- `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` and `DB_MIGRATION_ENABLED=false` were set outside the controlled DDL process. No local MySQL fallback was used.

## Before state

The fresh pre-migration baseline had 34 base tables. All seven 017 GPS fields were absent. The 016 location columns, both 016 indexes, and both 016 road-segment FKs were present. Migrations 014 and 015 were present and verified:

- The 014 staging tables were InnoDB / `utf8mb4_0900_ai_ci`, with the verified column counts (15, 18, 18), expected indexes, and zero rows.
- The 015 corridor table, its indexes, six region FKs, `road_segments.road_id`, its index, and its road-segment corridor FK were present. Corridor and segment tables were empty.
- `inspection_assignments.road_id` and `normalized_road_id` were both `VARCHAR(64) NOT NULL`, `utf8mb4_0900_ai_ci`. The three assignment rows had zero null road IDs, zero null normalized IDs, and three null `active_road_key` values.
- `inspection_assignments` had 25 columns after 016; `inspections` had 37 columns after 016.
- Existing indexes and FKs were inventoried. Both existing `inspections.assignment_id` FKs (`fk_inspections_assignment_id`, `inspections_ibfk_1`) were present with `SET NULL` / `CASCADE` and were not targeted.
- Baseline counts: `inspection_assignments=3`, `inspections=4`, `road_segments=0`, `road_corridors=0`, `osm_ingestion_batches=0`, `osm_ingestion_cells=0`, `osm_staged_ways=0`.

## Statement-by-statement result

1. **Succeeded:** `ALTER TABLE inspection_assignments MODIFY COLUMN road_id VARCHAR(64) NULL, MODIFY COLUMN normalized_road_id VARCHAR(64) NULL`.
   - Immediate strict-TLS check confirmed both remain `VARCHAR(64)`, `utf8mb4_0900_ai_ci`, now nullable.
   - `uq_assignments_active_road_key` remains unique on `active_road_key`; all four assignment FKs remained present.
   - Assignment row count remained 3. A SHA-256 over the original ordered column names and row values matched before and after: `5162AA6C358C58889131A65B22042AF89F5E5B15E9FA5CA47762B901148D7378`.
   - The seven target GPS columns on `inspections` were still absent at this checkpoint.
2. **Succeeded:** `ALTER TABLE inspections` adding the seven actual GPS/review columns.
   - This statement was run only after statement 1 passed its post-check.
   - The pre-existing 37 inspection columns and row values were fingerprinted before statement 2; after migration, the same 37 columns had the same values and order, excluding only the seven newly appended fields. Fingerprint: `42B4FBC4AD69A122C360695E176C32EC86B999C5A700785A3EC24CEB37A21352`.
   - Inspection row count remained 4.

No statement failed, and no DDL was retried.

## After-state verification

A new strict-TLS connection compared the live schema with migration 017 and the current models:

| New `inspections` column | Type | Nullability | Position |
|---|---|---|---:|
| `actual_latitude` | `DOUBLE` | NULL | 38 |
| `actual_longitude` | `DOUBLE` | NULL | 39 |
| `actual_gps_accuracy_m` | `DOUBLE` | NULL | 40 |
| `actual_location_captured_at` | `DATETIME` | NULL | 41 |
| `actual_location_source` | `VARCHAR(24)`, `utf8mb4_0900_ai_ci` | NULL | 42 |
| `assigned_actual_distance_m` | `DOUBLE` | NULL | 43 |
| `actual_location_review_status` | `VARCHAR(24)`, `utf8mb4_0900_ai_ci` | NULL | 44 |

All seven columns have no explicit default. The 16 location fields from migration 016 remain present. Assignment `road_id` and `normalized_road_id` now accept `NULL`; their type and collation remain unchanged. The unique active-road index remains present. Existing operational columns, index definitions, and all prior FKs remained intact, including both duplicate-equivalent assignment FKs on inspections and both 016 road-segment FKs. No extra table was created; the database still has 34 base tables.

| Table | Before | After |
|---|---:|---:|
| `inspection_assignments` | 3 | 3 |
| `inspections` | 4 | 4 |
| `road_segments` | 0 | 0 |
| `road_corridors` | 0 | 0 |
| `osm_ingestion_batches` | 0 | 0 |
| `osm_ingestion_cells` | 0 | 0 |
| `osm_staged_ways` | 0 | 0 |

## Regression tests

Run from `backend`; `TEST_DATABASE_URL` was empty so the project fixture used disposable SQLite files under `%TEMP%\srams-test-tmp\migration017`:

```powershell
<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q tests\test_assignment_integration_api.py tests\test_inspection_api.py tests\test_manual_assignment_location.py tests\test_admin_location_picker.py tests\test_road_corridors.py tests\test_gate_b_integration.py tests\test_schema_bootstrap_safety.py -W ignore::DeprecationWarning
```

Result: **35 passed, 0 failed, 0 skipped**, exit code 0. These tests used SQLite only. They do not verify live Aiven application workflows.

## Scope confirmation and remaining work

- Migration 018 or later: not executed.
- No existing FK was dropped or replaced; `inspections_ibfk_1` remains.
- No operational row was modified; before/after value fingerprints and row counts matched.
- No road assets, corridor links, OSM imports, or backfills were created.
- No `create_all()`, `init_db.py`, automatic schema bootstrap, or full application startup was used.
- Phase 3A backend integration has not started. This task stops at migration 017 and regression verification.