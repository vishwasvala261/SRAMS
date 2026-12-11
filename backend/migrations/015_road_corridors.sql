-- SRAMS Parent Road & Road Segment Architecture (MySQL 8.0 - Additive & Idempotent)
-- Introduces `road_corridors` (Parent Road) and nullable `road_segments.road_id` FK.
-- Safe for already-populated databases: never deletes, recreates, or mutates existing segment UUIDs.
-- Target database: active schema (`DATABASE()`, e.g. `srams_db`).
-- Aiven compatibility: region identifier FKs and road_ids use utf8mb4_0900_ai_ci,
-- matching the verified live admin_regions.region_id and road_segments table collation.

CREATE TABLE IF NOT EXISTS road_corridors (
  road_id VARCHAR(36) NOT NULL,
  road_code VARCHAR(64) NOT NULL,
  road_name VARCHAR(255) NULL,
  road_name_mr VARCHAR(255) NULL,
  road_name_gu VARCHAR(255) NULL,
  region_id VARCHAR(36) NULL,
  country_region_id VARCHAR(36) NULL,
  state_region_id VARCHAR(36) NULL,
  district_region_id VARCHAR(36) NULL,
  subdistrict_region_id VARCHAR(36) NULL,
  municipality_region_id VARCHAR(36) NULL,
  source_system VARCHAR(32) NOT NULL DEFAULT 'osm',
  external_road_id VARCHAR(128) NULL,
  road_type VARCHAR(64) NULL,
  geometry GEOMETRY NULL SRID 4326,
  min_lon DOUBLE NULL,
  min_lat DOUBLE NULL,
  max_lon DOUBLE NULL,
  max_lat DOUBLE NULL,
  active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (road_id),
  UNIQUE KEY uq_road_corridors_road_code (road_code),
  UNIQUE KEY uq_road_corridors_source_ext (source_system, external_road_id),
  KEY ix_road_corridors_road_name (road_name),
  KEY ix_road_corridors_road_type (road_type),
  KEY ix_road_corridors_region (region_id),
  KEY ix_road_corridors_state (state_region_id),
  KEY ix_road_corridors_district (district_region_id),
  KEY ix_road_corridors_municipality (municipality_region_id),
  KEY ix_road_corridors_active (active),
  KEY ix_road_corridors_bbox (min_lon, max_lon, min_lat, max_lat),
  CONSTRAINT fk_road_corridors_region FOREIGN KEY (region_id) REFERENCES admin_regions (region_id) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_road_corridors_country FOREIGN KEY (country_region_id) REFERENCES admin_regions (region_id) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_road_corridors_state FOREIGN KEY (state_region_id) REFERENCES admin_regions (region_id) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_road_corridors_district FOREIGN KEY (district_region_id) REFERENCES admin_regions (region_id) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_road_corridors_subdistrict FOREIGN KEY (subdistrict_region_id) REFERENCES admin_regions (region_id) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_road_corridors_municipality FOREIGN KEY (municipality_region_id) REFERENCES admin_regions (region_id) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 1. Conditionally add `road_segments.road_id` matching `road_corridors.road_id` collation (`utf8mb4_0900_ai_ci`)
SET @col_exists := (
  SELECT COUNT(*)
  FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'road_segments'
    AND COLUMN_NAME = 'road_id'
);
SET @sql_add_col := IF(
  @col_exists = 0,
  'ALTER TABLE road_segments ADD COLUMN road_id VARCHAR(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL AFTER segment_id',
  'SELECT 1'
);
PREPARE stmt_add_col FROM @sql_add_col;
EXECUTE stmt_add_col;
DEALLOCATE PREPARE stmt_add_col;

-- 2. Conditionally add index `ix_road_segments_road_id`
SET @idx_exists := (
  SELECT COUNT(*)
  FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'road_segments'
    AND INDEX_NAME = 'ix_road_segments_road_id'
);
SET @sql_add_idx := IF(
  @idx_exists = 0,
  'CREATE INDEX ix_road_segments_road_id ON road_segments (road_id)',
  'SELECT 1'
);
PREPARE stmt_add_idx FROM @sql_add_idx;
EXECUTE stmt_add_idx;
DEALLOCATE PREPARE stmt_add_idx;

-- 3. Conditionally add foreign key `fk_road_segments_road_corridor`
SET @fk_exists := (
  SELECT COUNT(*)
  FROM information_schema.TABLE_CONSTRAINTS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'road_segments'
    AND CONSTRAINT_NAME = 'fk_road_segments_road_corridor'
    AND CONSTRAINT_TYPE = 'FOREIGN KEY'
);
SET @sql_add_fk := IF(
  @fk_exists = 0,
  'ALTER TABLE road_segments ADD CONSTRAINT fk_road_segments_road_corridor FOREIGN KEY (road_id) REFERENCES road_corridors (road_id) ON DELETE SET NULL ON UPDATE CASCADE',
  'SELECT 1'
);
PREPARE stmt_add_fk FROM @sql_add_fk;
EXECUTE stmt_add_fk;
DEALLOCATE PREPARE stmt_add_fk;

-- ============================================================================
-- ROLLBACK STRATEGY (Manual execution only when reverting Migration 015)
-- Preserves all existing road_segments rows and their UUIDs:
--
-- ALTER TABLE road_segments DROP FOREIGN KEY fk_road_segments_road_corridor;
-- DROP INDEX ix_road_segments_road_id ON road_segments;
-- ALTER TABLE road_segments DROP COLUMN road_id;
-- DROP TABLE IF EXISTS road_corridors;
-- ============================================================================
