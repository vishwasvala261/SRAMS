# Migration Readiness — 2026-12-11

## Decision

This task authorized a read-only audit only. **No migrations were executed.** The observed object state is cleanly absent for 014–017 rather than partially applied. A separate review/approval is required before any database modification. The duplicate-FK removal is separately destructive and explicitly requires approval.

| Migration | Fresh live finding | Readiness assessment |
|---|---|---|
| 014 | All three staging tables absent; no partial object state. | Structurally ready for a separately approved additive apply. It creates staging schema only; no OSM import is implied. |
| Corrected 015 | `road_corridors` and `road_segments.road_id` absent. Live `admin_regions.region_id` is compatible (`VARCHAR(36)`, `utf8mb4_0900_ai_ci`); `road_segments.segment_id` is a matching `VARCHAR(36)` PK. | Structurally ready for separate review/approval. Apply only after rechecking exact preconditions and its conditional SQL behavior. No corridor backfill is part of 015. |
| 016 | All 16 location columns across assignments/inspections absent; target tables exist; `road_segments.segment_id` is the PK referenced by both planned FKs. No partial 016 state. | DDL prerequisites appear compatible; migration file itself says separate explicit approval is required. Multi-action ALTERs can partially apply; require per-object postchecks. |
| 017 | All seven GPS/review fields absent. Assignment `road_id` and `normalized_road_id` are `VARCHAR(64) NOT NULL`; `active_road_key` is nullable and uniquely indexed. Migration 016 is not applied. | **Not ready** until 016 is fully applied and separately approved; 017 source is draft-only and needs explicit approval. Do not execute it in the current phase. |

## Runtime/data notes

The existing assignment and inspection tables have exact counts of 3 and 4. The source indicates 017 changes assignment road identifiers to nullable, preserving the existing active-road unique index; no data values were inspected. Existing duplicate assignment FK should be reviewed separately but its removal is not a prerequisite to these four migrations unless the deployment tool requires a clean constraint set.

There is no migration history table. Treat the live catalog as the source of truth and capture a fresh before/after state for every separately approved migration. No migrations, DDL, DML, imports or backfills occurred in this task.
