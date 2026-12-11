-- DRAFT ONLY. Not approved and never executed by this work.
-- Preconditions: Migration 016 is fully applied; actual table definitions,
-- collations, keys, and constraints have been reviewed against the target schema.
-- MySQL DDL implicitly commits; take and verify a full backup first.

ALTER TABLE inspection_assignments
  MODIFY COLUMN road_id VARCHAR(64) NULL,
  MODIFY COLUMN normalized_road_id VARCHAR(64) NULL;

-- The existing uq_assignments_active_road_key unique index is intentionally
-- retained. Application code stores NULL for unmatched and completed rows and
-- the canonical road key for active matched rows. MySQL unique indexes permit
-- multiple NULL values, so unmatched pins do not collide.

ALTER TABLE inspections
  ADD COLUMN actual_latitude DOUBLE NULL,
  ADD COLUMN actual_longitude DOUBLE NULL,
  ADD COLUMN actual_gps_accuracy_m DOUBLE NULL,
  ADD COLUMN actual_location_captured_at DATETIME NULL,
  ADD COLUMN actual_location_source VARCHAR(24) NULL,
  ADD COLUMN assigned_actual_distance_m DOUBLE NULL,
  ADD COLUMN actual_location_review_status VARCHAR(24) NULL;

-- Deployment must stop if any target column already exists or if 016 is partial;
-- do not blindly rerun this non-idempotent draft. No legacy rows are rewritten.
