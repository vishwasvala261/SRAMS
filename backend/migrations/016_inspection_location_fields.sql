-- Additive inspection map-location contract.
-- Review against the live schema before applying. This migration is NOT part of
-- the previously approved live database migration set and must not be applied
-- without separate explicit approval.

ALTER TABLE inspection_assignments
  ADD COLUMN road_segment_id VARCHAR(36) NULL,
  ADD COLUMN latitude DOUBLE NULL,
  ADD COLUMN longitude DOUBLE NULL,
  ADD COLUMN location_match_status VARCHAR(24) NULL,
  ADD COLUMN location_source VARCHAR(24) NULL,
  ADD COLUMN admin_region_id VARCHAR(36) NULL,
  ADD COLUMN admin_region_name VARCHAR(200) NULL,
  ADD COLUMN match_distance_m DOUBLE NULL,
  ADD INDEX ix_assignments_road_segment_id (road_segment_id),
  ADD CONSTRAINT fk_assignments_road_segment
    FOREIGN KEY (road_segment_id) REFERENCES road_segments (segment_id)
    ON DELETE SET NULL ON UPDATE CASCADE;

ALTER TABLE inspections
  ADD COLUMN road_segment_id VARCHAR(36) NULL,
  ADD COLUMN latitude DOUBLE NULL,
  ADD COLUMN longitude DOUBLE NULL,
  ADD COLUMN location_match_status VARCHAR(24) NULL,
  ADD COLUMN location_source VARCHAR(24) NULL,
  ADD COLUMN admin_region_id VARCHAR(36) NULL,
  ADD COLUMN admin_region_name VARCHAR(200) NULL,
  ADD COLUMN match_distance_m DOUBLE NULL,
  ADD INDEX ix_inspections_road_segment_id (road_segment_id),
  ADD CONSTRAINT fk_inspections_road_segment
    FOREIGN KEY (road_segment_id) REFERENCES road_segments (segment_id)
    ON DELETE SET NULL ON UPDATE CASCADE;
