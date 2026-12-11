# Manual Pin Migration Plan — Draft Only

**Status:** Design draft; not approved or executed. No database connection was made.

## 1. Verified source schema assumptions

Source migration 007 defines `inspection_assignments.road_id VARCHAR(64) NOT NULL` and `normalized_road_id VARCHAR(64) NOT NULL`. It defines `active_road_key VARCHAR(64) NULL` with unique key `uq_assignments_active_road_key`. `normalized_road_id` has a non-unique index `ix_assignments_road_id`. No FK or generated column is defined for assignment road IDs. ORM `InspectionAssignment` matches those nullability and uniqueness rules. The inspection table road ID is already nullable.

Migration 016 adds coordinates, segment, match state/source, region and distance fields to both assignments and inspections, with a segment FK and index. It does not alter assignment road-ID nullability or add actual engineer GPS quality/discrepancy fields.

These are migration-file facts only. The deployed Aiven schema, actual index/constraint names, MySQL/Aiven version, and whether 016 has been applied are deliberately unverified because the task prohibits connecting to any database.

## 2. Proposed location semantics

Use canonical uppercase states in API/storage: `MATCHED` and `UNMATCHED`. Use canonical sources including `ROAD_SEGMENT` and `MANUAL_PIN`; preserve legacy values through explicit normalization at the API boundary where needed.

| Field | MATCHED | UNMATCHED |
| --- | --- | --- |
| `road_id` | Required genuine road identity | NULL |
| `normalized_road_id` | Required canonical key | NULL |
| `active_road_key` | Canonical road key while active; NULL when completed | NULL |
| `road_segment_id` | Required when selection resolves to a segment | NULL |
| Latitude/longitude | Required valid WGS84 | Required valid WGS84 |
| Match status/source | `MATCHED` / source recorded | `UNMATCHED` / `MANUAL_PIN` |
| Match distance | Non-negative, when calculated | NULL |
| Region | Resolved authorized jurisdiction | Resolved authorized jurisdiction where possible; backend validation still required |

If road identity is not independently available, do not put a segment UUID or display label into `road_id`. A matched location whose road ID cannot be resolved safely should remain unsupported/rejected until a valid identity policy is defined.

## 3. Required schema delta

The implementation draft is `backend/migrations/017_manual_pin_and_actual_gps.sql`, which assumes 016 is fully applied. It widens assignment road ID nullability and adds separate actual-GPS fields. It is deliberately non-idempotent and must not be run until preflight confirms the exact state.

1. Retain 016's location columns and segment FK/indexes.
2. Change `inspection_assignments.road_id` and `normalized_road_id` to nullable.
3. Retain the unique `active_road_key` key. The service sets it to NULL for unmatched assignments and completed assignments, and to the canonical road key for active matched assignments. MySQL's multiple-NULL unique-index behavior permits multiple unmatched rows while maintaining matched duplicate protection.
4. Keep `ix_assignments_road_id` as a non-unique lookup index; NULL values are supported.
5. The draft does not add a DB check constraint. Backend validation enforces state shape; a check constraint may be proposed after deployed-version and legacy-value review.
6. Avoid adding a road FK: current road IDs are string identities with no assignment FK target in the source schema, and a corridor FK would conflate roads and segments unless the application contract is deliberately changed.

If 016 is absent, first approve and apply the reviewed 016, then review/apply 017 separately. If 016 is partial, stop and generate a state-specific recovery migration after a read-only baseline. Never edit/replay an already-applied migration.

## 4. Actual inspection location

The current 016 `inspections.latitude/longitude` fields are copied from the assignment in the existing engineer workflow, so they describe the assigned target, not actual engineer GPS. Do not reinterpret them in place. Migration 017 adds `actual_latitude`, `actual_longitude`, `actual_gps_accuracy_m`, `actual_location_captured_at`, `actual_location_source`, `assigned_actual_distance_m`, and `actual_location_review_status`.

The application draft reads the review thresholds from `GIS_GPS_MAX_ACCURACY_M` (default 50 m) and `SRAMS_LOCATION_DISCREPANCY_REVIEW_M` (default 100 m). These defaults require product review before live activation. Coordinates remain independent, and geodesic discrepancy is computed server-side. Existing `latitude/longitude` remain the assigned target for compatibility.

## 5. Preflight SQL for a future approved window (READ ONLY)

Run only after explicit approval to perform a preflight and after backup strategy review. These are SELECT-only examples; schema names should be explicitly confirmed first.

```sql
SELECT VERSION(), DATABASE();
SHOW CREATE TABLE inspection_assignments;
SHOW CREATE TABLE inspections;
SHOW CREATE TABLE road_segments;
SELECT TABLE_NAME, COLUMN_NAME, IS_NULLABLE, COLUMN_TYPE
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN ('inspection_assignments', 'inspections')
  AND COLUMN_NAME IN ('road_id', 'normalized_road_id', 'active_road_key',
                      'road_segment_id', 'latitude', 'longitude',
                      'location_match_status', 'location_source');
SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX) AS columns_in_index
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN ('inspection_assignments', 'inspections')
GROUP BY TABLE_NAME, INDEX_NAME, NON_UNIQUE;
SELECT TABLE_NAME, CONSTRAINT_NAME, CONSTRAINT_TYPE
FROM information_schema.TABLE_CONSTRAINTS
WHERE CONSTRAINT_SCHEMA = DATABASE()
  AND TABLE_NAME IN ('inspection_assignments', 'inspections');
```

Also report row counts, current NULL counts, duplicate active road keys, location-state value counts, and segment FK targets before DDL. Do not expose credentials.

## 6. Migration execution order (not authorized here)

1. Explicitly confirm target host/schema and deployed migration state; establish whether 016 is absent, complete, or partial.
2. Produce and checksum a full backup; perform a restore verification in an isolated temporary schema where feasible.
3. Capture read-only baseline counts, schema definitions, uniqueness checks and location-field distributions.
4. Review whether to apply 016 followed by 017 or to create a state-specific forward repair; never apply 017 before 016.
5. Review DDL and rollback/recovery plan; obtain separate explicit approval for this new schema migration.
6. Apply in a maintenance window using controlled, statement-by-statement execution with failure stop conditions.
7. Verify column nullability, exact indexes/FKs/checks, row counts, matched duplicate protection, and multiple NULL unmatched rows in an isolated test before enabling live feature flag.

No migration, backup, SQL preflight, or live database operation has been performed as part of this draft.

## 7. Compatibility and data preservation

- Existing assignment rows already have non-null road IDs according to migration 007, so making the columns nullable is widening and should preserve values.
- Do not rewrite existing active road keys or legacy locations.
- Existing unique `active_road_key` behavior must be retained. Service code is responsible for never assigning a non-null key to unmatched rows.
- Segment FK `ON DELETE SET NULL` can turn a previously matched record into a null-segment record. This must not silently make it `UNMATCHED`; define a controlled status transition/audit or use a restrictive FK after product review.
- Do not change road name/location nullability without a separate compatibility review. The UI can label manual locations honestly while keeping legacy required display fields, but a dedicated location label field may be preferable.
- Existing assignment history JSON remains append-only. New correction events should include old/new location states, road IDs, coordinates, actor, timestamp and required reason.

## 8. Rollback and recovery

Changing `NOT NULL` to `NULL` is not safely reversed after unmatched rows are written. Rollback would require resolving every unmatched record to a genuine road or exporting/preserving the data while feature writes are disabled. Never fill fake IDs to make rollback pass. Prefer forward repair. Restore only from the verified pre-change backup after explicit incident approval and with accepted data-loss window.

## 9. Approval requirements

This migration is outside prior authorization. It requires separate explicit approval after the actual deployed schema, backup, preflight and DDL are reviewed. This file is a proposal only. Do not connect to Aiven, local MySQL, or any other database under the current task.
