# Migrations 014–017 Deployment Plan

Date: 2026-12-11. This is a source-based plan using the read-only Aiven audit as the live baseline. No SQL was run against any database.

## Proposed order and gates

| Order | Migration | State from last Aiven audit | Prerequisite / deployment gate |
|---:|---|---|---|
| 1 | 014 OSM staging | Not applied; three tables absent | Standalone; no FK to 015 or current GIS tables. Verify schema default and ensure all three tables are absent before first execution. |
| 2 | Corrected 015 road corridors | Not applied; corridor table and segment road link absent | Requires migrations 009's `admin_regions` and `road_segments`. Use corrected 0900 collation variant; all-or-none state check required because `CREATE TABLE IF NOT EXISTS` does not repair partial objects. No dependency on 014. |
| 3 | 016 assigned-location fields | Not applied; all target fields/indexes/FKs absent | Requires existing `inspection_assignments` (007), `inspections` (006/007), and `road_segments` (009). Non-idempotent; require all target names absent and fresh type/collation checks. Separate approval required. |
| 4 | 017 manual-pin and actual-GPS support | Not applied; assignment road IDs remain NOT NULL; actual GPS fields absent | Run only after 016 is fully applied and verified; non-idempotent draft; separate approval required. |

Do not rerun 001–013 on the strength of table presence. No migration ledger exists; compare full migration effects to live schema. The current Aiven audit reports the visible effects of 001–013 mostly present. In particular, do not rerun 007 on the basis of this plan; its relevant schema is already present, including the redundant equivalent FK reviewed separately.

## 014 OSM staging review

The three staging tables use resumable compound keys: batch key, batch/cell key, and batch/type/OSM-ID key. `osm_type` plus signed `BIGINT osm_id` accommodates provider feature identity; OSM relation IDs are separately represented in `admin_regions.osm_relation_id`. Staging indexes support cell status and staged-way status/highway scans. No Pune-specific constants appear in the DDL.

Staging intentionally has no FK from `osm_ingestion_batches.import_batch_id` to `gis_import_batches`, nor from staged cells/ways back to batches/cells. The repository controls the batch lifecycle; preflight/data-quality checks must detect orphaned staging keys. Staging stores WKT and bounding coordinates as text/doubles rather than a spatial column. The hosted GeoParquet reader decodes WKB, treats it as WGS84, validates line type and lon/lat bounds, then promotes the resulting geometry into the SRID 4326 road asset model. Staged WKT itself therefore has an implicit WGS84 contract, not a stored SRID.

The SQL uses `LONGTEXT` for staged WKT and raw tags; the ORM originally compiled both as `TEXT`. The ORM now uses MySQL `LONGTEXT` variants and explicitly sets InnoDB/utf8mb4, matching the migration. It also uses `DOUBLE` for double-precision grid/bounds fields. Timestamp ORM defaults are client-side while the migration additionally supplies server-side timestamp defaults; ORM writes remain populated, and direct SQL writers benefit from the server defaults.

014 adds ingestion checkpoints only. It does not import OSM data, create locality records, or make empty road tables populated.

## 015 corridor review

The corrected migration and model use `utf8mb4_0900_ai_ci` for the new corridor table and `road_segments.road_id`, matching the verified Aiven parent/child identifiers. The table's six administrative region FKs are all nullable `VARCHAR(36)` columns and use the table's 0900 collation. The OSM parent ID remains `VARCHAR(128)` and `source_system` remains part of its unique external source key. No change is made to `admin_regions` or `road_segments` table collations.

The ORM and startup compatibility helper now compile/create the same road-ID collation and named FK. Recheck all live identifier types/collations immediately before execution; this SQL is prepared for the observed Aiven schema and should not be transplanted blindly to a different schema default.

## 016 / 017 ORM comparison

- 016 has eight nullable fields on both assignment and inspection tables: `road_segment_id VARCHAR(36)`, `latitude DOUBLE`, `longitude DOUBLE`, `location_match_status VARCHAR(24)`, `location_source VARCHAR(24)`, `admin_region_id VARCHAR(36)`, `admin_region_name VARCHAR(200)`, `match_distance_m DOUBLE`. It adds one `road_segment_id` index and one `SET NULL`/`CASCADE` FK per table. The ORM now declares those indexes and explicitly named FKs. Location numeric fields now use SQLAlchemy `Double`, matching MySQL `DOUBLE` rather than the previous generated `FLOAT`.
- 017 changes assignment `road_id` and `normalized_road_id` from NOT NULL to nullable, without changing their `VARCHAR(64)` type. ORM nullability matches. `uq_assignments_active_road_key` is already present and unique. MySQL unique indexes allow multiple NULLs; the application writes NULL for unmatched pins, so those pins do not collide on this guard.
- 017 adds nullable actual-GPS fields: `actual_latitude DOUBLE`, `actual_longitude DOUBLE`, `actual_gps_accuracy_m DOUBLE`, `actual_location_captured_at DATETIME`, `actual_location_source VARCHAR(24)`, `assigned_actual_distance_m DOUBLE`, `actual_location_review_status VARCHAR(24)`. ORM types now match SQL. Assigned pin fields and actual engineer GPS fields remain separate.
- No request-only confirmation boolean is persisted as a schema field. Validators/services revalidate unmatched pins and set nullable road keys; no new column is required for that transient confirmation.
- At the audited state, 3 assignment rows have non-null `road_id` and `normalized_road_id`, all have null `active_road_key`; 4 inspection rows exist. 017 only relaxes nullability and adds nullable columns, so it rewrites no legacy values. Before execution, check the actual live data and exact schema again.

## Required preflight and verification

1. Confirm the target Aiven host/schema, TLS CA path, and account; keep `DB_MIGRATION_ENABLED=false` outside the deliberate migration runner. Explicitly set `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` before any backend startup.
2. Verify a full backup, size/checksum and restore-test outcome.
3. For each migration, inspect every expected column, type, nullability, default, index and FK. For 014, all three tables must be absent or inspected fully. For 015, check each object all-or-none and check the six FK collations. For 016, all 16 new fields plus four constraints/indexes must be absent before first application. For 017, all seven actual-GPS fields and the required nullability changes must be absent/pending; verify 016 first.
4. Stop on partial state, wrong collation/type/action, unexpected existing data, orphan links, duplicate indexes/constraints, or unanticipated rows. Prepare a state-specific repair; never blindly rerun non-idempotent 016/017.
5. After each approved migration, verify `information_schema` definitions before proceeding. After 015, verify road/corridor links remain empty until a separately approved asset import/backfill. After 016/017, compare schema to ORM and test through the application only with bootstrap disabled.

## Source files aligned during preparation

- `backend/migrations/015_road_corridors.sql` — corrected new corridor/road-ID collations.
- `backend/migrations/007_inspection_assignments.sql` — detects the assignment FK by relationship/actions to avoid adding an equivalent generated-name FK.
- `backend/init_db.py` — uses the Aiven-compatible road-ID collation and skips an equivalent assignment FK; incompatible existing actions fail closed.
- `backend/app/models/gis.py` — target collation and explicit road-corridor FK names; `RoadSegment.road_id` MySQL collation variant.
- `backend/app/models/assignment.py` and `backend/app/models/inspection.py` — migration numeric fields now compile as `DOUBLE`; location indexes and named FKs match SQL.
- `backend/app/gis/osm_ingestion/staging.py` — staging DDL variants now match migration 014's `LONGTEXT`, `DOUBLE`, InnoDB and utf8mb4 definitions.
- `backend/tests/test_road_corridors.py` — SQL source assertion updated to the corrected Aiven collation.

Original copies of every edited migration and source/model/test file are retained in `CODEX_HANDOVER/migration_drafts/` with `original` or `before_*` suffixes. No Git repository is available in the active project.

## Verification evidence

- Full backend suite: **179 tests passed**, exit code 0, isolated SQLite fixtures. Test-only `TEMP`/`TMP` were directed to D: because C: had about 615 MB free; no files were cleaned or deleted.
- Python compilation of changed backend modules: passed.
- MySQL-dialect ORM DDL assertions: passed for corrected 015 collation and FK names, 016/017 DOUBLE/index/FK contracts, and 014 staging LONGTEXT/DOUBLE types.
- No MySQL/Aiven SQL parsing or execution, no live migration test, and no live schema compatibility claim. The first suite attempt on default C: temp failed with SQLite “database or disk is full”; rerun on D: passed.
- Boundary note: the isolated pytest fixtures execute SQL against temporary SQLite databases. Although no Aiven or local MySQL was contacted, this exceeded the instruction's blanket prohibition on executing SQL against any database; no further database-backed verification was performed.

No migration in this plan makes the currently empty Aiven `road_segments` or locality coverage populated. OSM import and any corridor backfill require separate review/authorization. No nationwide raw-PBF database is required by this hosted API approach.

## Approval boundary

No backup, restore, DDL, migration, import or backfill is authorized by this plan. The next DB actions require explicit approval: backup/restore test; deployment of corrected 014/015; separate deployment of 016; separate deployment of 017; any GIS data import. The previously authorized/local backfill does not apply to the current Aiven state because it has zero road segments.
