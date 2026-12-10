-- SRAMS Regional Activation Schema Upgrade (MySQL 8.0 - Safe & Idempotent)
-- Safely adds activation metadata to admin_regions and municipality_region_id to road_segments
-- even if migration 002 already created some or all of these columns/indexes.

USE `srams_db`;

SET @col_act := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'admin_regions' AND COLUMN_NAME = 'activation_status'
);
SET @sql_act := IF(
  @col_act = 0,
  'ALTER TABLE `admin_regions` ADD COLUMN `activation_status` VARCHAR(24) NOT NULL DEFAULT ''inactive'' AFTER `verification_status`, ADD COLUMN `activated_at` DATETIME NULL AFTER `activation_status`, ADD KEY `ix_admin_regions_activation` (`activation_status`)',
  'SELECT ''admin_regions activation columns already present'' AS info'
);
PREPARE stmt_act FROM @sql_act;
EXECUTE stmt_act;
DEALLOCATE PREPARE stmt_act;

SET @col_muni := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'road_segments' AND COLUMN_NAME = 'municipality_region_id'
);
SET @sql_muni := IF(
  @col_muni = 0,
  'ALTER TABLE `road_segments` ADD COLUMN `municipality_region_id` VARCHAR(36) NULL AFTER `subdistrict_region_id`, ADD KEY `ix_road_segments_municipality` (`municipality_region_id`), ADD CONSTRAINT `fk_road_segments_municipality` FOREIGN KEY (`municipality_region_id`) REFERENCES `admin_regions` (`region_id`)',
  'SELECT ''road_segments.municipality_region_id already present'' AS info'
);
PREPARE stmt_muni FROM @sql_muni;
EXECUTE stmt_muni;
DEALLOCATE PREPARE stmt_muni;
