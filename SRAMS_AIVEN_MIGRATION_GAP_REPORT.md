# SRAMS Aiven Migration Gap Report

Audit date: 2026-12-10 22:35 UTC  
Target: `srams_db` on Aiven MySQL `8.4.13`, TLS cipher `TLS_AES_256_GCM_SHA384`. This audit used read-only transactions and made no database changes.

## Status summary

There is no migration ledger table. Statuses below are inferred from live objects and required columns/indexes, not proven by a recorded migration run.

| Migration | Observed status | Evidence / remaining work |
|---|---|---|
| 001 | Present | Core portal schema exists and has live records. |
| 002 | Present | `admin_sessions` exists (13 rows). |
| 003 | Present | `engineers` exists (2 rows). |
| 004 | Present | Sequence counter exists; `engineers.other_qualification` exists. |
| 005 | Present | `engineer_sessions` exists (10 rows). |
| 006 | Present | Inspection tables/counters exist with data. |
| 007 | Present | Assignment, notification, activity, counter tables and related columns/indexes exist. A duplicate pair of FKs exists on `inspections.assignment_id`. |
| 008 | Present | `departments.governing_body_name_key` and unique index `uq_departments_municipal_body` exist. |
| 009 | Present | National GIS base tables and WGS84 spatial columns exist. Road table is empty; `admin_regions` contains 3 rows. |
| 010 | Present | Region activation fields and municipality linkage exist. |
| 011 | Present | `road_way_metadata` exists, 0 rows. |
| 012 | Present | `revoked_auth_tokens`, `civil_engineers`, and `road_maintenance_actions` exist. |
| 013 | Present | `assigned_engineer_code`, `scheduled_date`, `evidence_original_key`, `evidence_redacted_key`, and `evidence_privacy_status` exist. |
| 014 | Pending | Missing `osm_ingestion_batches`, `osm_ingestion_cells`, `osm_staged_ways`. |
| 015 | Pending | Missing `road_corridors`, `road_segments.road_id`, `ix_road_segments_road_id`, and `fk_road_segments_road_corridor`. |
| 016 | Pending / separate approval required | Eight location columns plus index/FK are missing from both `inspection_assignments` and `inspections`. The migration file states it is outside the prior approved set. |

## Conflicts and risks

- **No Aiven road network:** `road_segments`, `road_segment_sources`, `road_way_metadata`, and `gis_import_batches` each have 0 rows. Applying 015 will not create roads; corridor backfill would have zero inputs. No local GIS import is authorized.
- **Old collation precondition is false:** `departments` has 3 rows, `department_id_counters` 3, `administrators` 12, `civil_engineers` 0. Only one of the four tables formerly assumed empty is empty now. Do not run the planned four-table conversion unchanged.
- **All 30 current tables use `utf8mb4_0900_ai_ci`**, while some migration DDL specifies `utf8mb4_unicode_ci`. Existing FKs currently coexist under the live collation. Do not blanket-convert populated tables; review exact target DDL and FK/index behavior before any approval.
- **Redundant FK:** `inspections.assignment_id` has constraints `fk_inspections_assignment_id` and `inspections_ibfk_1` to the same parent key. Do not ad hoc drop either during migration.
- **No migration ledger:** compare live schema immediately before any future migration; do not rely on local snapshot history or blindly replay migration files.
- **Auto-bootstrap hazard:** `SRAMS_AUTO_SCHEMA_BOOTSTRAP` is unset in `.env`; `backend/run.py` defaults to `1` and calls schema initialization. `DB_MIGRATION_ENABLED=false` does not disable that path. Set process env `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` before any backend launch.

## Readiness and recommended order

**NO-GO for migrations/backfill.** First take and verify a full Aiven backup; verify checksum and restore it to a separate temporary schema where feasible. Reconfirm Aiven identity and row counts. Then prepare an Aiven-specific migration plan accounting for populated tables, current `0900` collation, duplicate FK metadata, and empty road tables. Apply only after explicit authorization, checking each object after each approved step. Keep 016 and any GIS data import outside scope unless separately approved. Backfill only after Aiven road segments exist.
