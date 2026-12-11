# SRAMS Aiven Current Baseline

Date: 2026-12-11 (Asia/Kolkata)  
Scope: fresh read-only revalidation required by the Pan-India execution prompt.  
Target: Aiven MySQL schema `srams_db`.

## Connection verification

- Configured Aiven DNS name: `mysql-22f1fd88-srams.b.aivencloud.com`; port `28296`.
- Backend-resolved schema: `srams_db`; MySQL version `8.4.13`; server identity `mysql-22f1fd88-1`; authenticated user `avnadmin` (no credential value included).
- TLS session cipher: `TLS_AES_256_GCM_SHA384`.
- Backend driver uses PyMySQL `ssl: {ca: DB_SSL_CA}`. Inspection of the installed driver confirms a supplied CA defaults to `CERT_REQUIRED` and hostname checking enabled; no TLS verification bypass is configured.
- Each audit connection was put in read-only transaction mode and used only `SELECT`/`INFORMATION_SCHEMA` queries.
- `DB_MIGRATION_ENABLED=false`. `SRAMS_AUTO_SCHEMA_BOOTSTRAP` is unset; the runner defaults to enabled, so all subsequent backend launches must explicitly set `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0`.
- The active application configuration resolves to Aiven. The loader still has a local `127.0.0.1` fallback if DB environment variables are absent; no local MySQL database connection was made. Application modules use the configured backend database object; isolated tests use SQLite and the OSM staging CLI has its own explicitly supplied staging URL.

## Live inventory

There are 30 InnoDB tables and 107 total rows. All 30 tables currently use `utf8mb4_0900_ai_ci`.

| Table | Rows | Table | Rows |
|---|---:|---|---:|
| `admin_regions` | 3 | `admin_sessions` | 13 |
| `administrators` | 12 | `ai_detection_results` | 0 |
| `assignment_activity_history` | 7 | `assignment_id_counters` | 2 |
| `citizen_reports` | 0 | `civil_engineers` | 0 |
| `department_id_counters` | 3 | `departments` | 3 |
| `engineer_sequence_counters` | 2 | `engineer_sessions` | 10 |
| `engineers` | 2 | `gis_import_batches` | 0 |
| `gis_source_mappings` | 0 | `image_privacy_records` | 0 |
| `inspection_assignments` | 3 | `inspection_damage_types` | 6 |
| `inspection_id_counters` | 2 | `inspection_photographs` | 18 |
| `inspection_safety_hazards` | 2 | `inspections` | 4 |
| `notifications` | 15 | `revoked_auth_tokens` | 0 |
| `road_assessments` | 0 | `road_maintenance_actions` | 0 |
| `road_segment_relationships` | 0 | `road_segment_sources` | 0 |
| `road_segments` | 0 | `road_way_metadata` | 0 |

Administrative regions are Maharashtra, Pune district, and Pune Municipal Corporation; all three geometries are valid SRID 4326 polygons. Spatial columns reported by `information_schema.st_geometry_columns`:

| Table | Column | SRID | Type |
|---|---|---:|---|
| `admin_regions` | `geometry` | 4326 | `geometry` |
| `road_segments` | `geometry` | 4326 | `geometry` |

The Aiven schema contains boundary features only: road segments, road provenance, road metadata, GIS import batches, and GIS source mappings each have zero rows. `road_corridors` is absent. No migration/version ledger exists.

## Migration evidence

Schema objects support migrations 001–013 being present; this is inferred, not recorded in a ledger. Migration 014's three staging tables, migration 015's corridor table and `road_segments.road_id` objects, and migration 016's eight location fields on each of `inspection_assignments` and `inspections` are absent.

`departments` (3 rows), `department_id_counters` (3), and `administrators` (12) are populated. Therefore the prior precondition that all four portal tables were empty is false. The duplicate FK pair on `inspections.assignment_id` is documented in the migration gap report.

## Readiness decision

**NO-GO for schema changes and backfill.** Existing Aiven operational data must be preserved. Applying 015 would not create roads, and corridor backfill would have no input segments. Do not import local or nationwide GIS data without separate approval. Before any write, obtain a verified full Aiven backup, record a fresh schema/count baseline, review exact DDL against the populated live schema, and obtain applicable authorization. Migration 016 remains separately approval-gated.

## Operations, evidence, and next action

- Re-resolved the backend URL and CA path without printing credentials, verified DNS via the successful TLS MySQL session, read database identity and TLS cipher, counted tables, and read spatial metadata.
- No writes, migrations, backfill, startup bootstrap, local MySQL connection, or import were executed.
- Evidence detail: [`SRAMS_AIVEN_SCHEMA_AUDIT.md`](SRAMS_AIVEN_SCHEMA_AUDIT.md), [`SRAMS_AIVEN_MIGRATION_GAP_REPORT.md`](SRAMS_AIVEN_MIGRATION_GAP_REPORT.md), and [`SRAMS_AIVEN_DATA_INVENTORY.md`](SRAMS_AIVEN_DATA_INVENTORY.md).
- Next action: continue the code and architecture audit. Do not launch the backend unless `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` is set in that process.
