# Aiven Schema Audit — 2026-12-11

## Scope and method

Fresh read-only queries were run against authenticated `srams_db` over TLS with certificate and hostname verification. Queries inspected `INFORMATION_SCHEMA`, table metadata, spatial metadata, constraints, indexes, and aggregate counts. No row payloads were retrieved; no DDL/DML, app bootstrap, migration, import or backfill was run.

## Database inventory

There are **30 base tables**, all reported as InnoDB with table default collation `utf8mb4_0900_ai_ci`. `INFORMATION_SCHEMA.TABLES.TABLE_ROWS` is approximate. A migration tracking/history table (for example `schema_migrations` or `alembic_version`) was not found.

| Table | Approx. rows | Table | Approx. rows |
|---|---:|---|---:|
| `admin_regions` | 3 | `admin_sessions` | 13 |
| `administrators` | 11 | `ai_detection_results` | 0 |
| `assignment_activity_history` | 0 | `assignment_id_counters` | 0 |
| `citizen_reports` | 0 | `civil_engineers` | 0 |
| `department_id_counters` | 0 | `departments` | 3 |
| `engineer_sequence_counters` | 0 | `engineer_sessions` | 8 |
| `engineers` | 0 | `gis_import_batches` | 0 |
| `gis_source_mappings` | 0 | `image_privacy_records` | 0 |
| `inspection_assignments` | 3 | `inspection_damage_types` | 6 |
| `inspection_id_counters` | 0 | `inspection_photographs` | 18 |
| `inspection_safety_hazards` | 3 | `inspections` | 4 |
| `notifications` | 15 | `revoked_auth_tokens` | 0 |
| `road_assessments` | 0 | `road_maintenance_actions` | 0 |
| `road_segment_relationships` | 0 | `road_segment_sources` | 0 |
| `road_segments` | 0 | `road_way_metadata` | 0 |

Exact aggregate counts confirmed: `admin_regions` 3, `road_segments` 0, `road_segment_sources` 0, `road_way_metadata` 0, `gis_import_batches` 0, `gis_source_mappings` 0, `inspection_assignments` 3, `inspections` 4. These are aggregates only. The Aiven database currently contains no Pune road-segment dataset evidence.

## Spatial data

`admin_regions.geometry` and `road_segments.geometry` are spatial columns using SRID 4326 / WGS 84. Both tables have spatial indexes (`sx_admin_regions_geometry`, `sx_road_segments_geometry`). `road_segments` currently has zero rows.

## Migration object state

| Migration | Live state |
|---|---|
| 014 | `osm_ingestion_batches`, `osm_ingestion_cells`, `osm_staged_ways` are all absent; their indexes therefore are absent. |
| Corrected 015 | `road_corridors` and `road_segments.road_id` are absent; corresponding corridor table indexes/FKs and road ID index/FK are absent. |
| 016 | All eight location columns are absent from each of `inspection_assignments` and `inspections`; both location indexes and segment FKs are absent. No partial 016 fields were found. |
| 017 | All seven actual-GPS/review columns are absent from `inspections`. `inspection_assignments.road_id` and `normalized_road_id` are currently `VARCHAR(64) NOT NULL`; 017 would make both nullable. |

## Current schema and ORM comparison

- `admin_regions`: model columns match live columns in the compared metadata.
- `road_segments`: model expects `road_id`; live column is absent.
- `road_corridors`: ORM model exists; live table is absent.
- `inspection_assignments`: the eight migration-016 model columns are absent live.
- `inspections`: the eight migration-016 fields and seven migration-017 fields expected by the current model are absent live.
- Staging-table SQL has no matching registered ORM models; its three tables are absent live.

Full relevant column, key, index and FK metadata was queried. Exact definitions for `admin_regions.region_id`, `road_segments.segment_id`, assignment IDs and road IDs are recorded in the collation/FK reports.

## Risks and conflicts

Two identical `inspections.assignment_id → inspection_assignments.assignment_id` FKs exist. Both are `ON DELETE SET NULL ON UPDATE CASCADE`. Aggregate orphan count is **0**. This is an unnecessary duplicate constraint; any removal remains gated for user approval. There is no migration ledger, so future deployment must use object-by-object before/after verification rather than a tracking-table claim.
