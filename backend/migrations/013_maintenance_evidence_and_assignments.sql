-- SRAMS Maintenance Work-Order Assignment & Inspection Evidence Columns (MySQL 8.0 - Safe, Additive & Idempotent)
-- Modifies ONLY the small `road_maintenance_actions` operational table (never `road_segments`,
-- `admin_regions`, `citizen_reports`, or external D:\ InnoDB tablespaces).

USE `srams_db`;

SET @c1 := (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'road_maintenance_actions' AND COLUMN_NAME = 'assigned_engineer_code');
SET @s1 := IF(@c1 = 0, 'ALTER TABLE `road_maintenance_actions` ADD COLUMN `assigned_engineer_code` VARCHAR(32) NULL AFTER `department_id`', 'SELECT 1');
PREPARE p1 FROM @s1; EXECUTE p1; DEALLOCATE PREPARE p1;

SET @c2 := (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'road_maintenance_actions' AND COLUMN_NAME = 'scheduled_date');
SET @s2 := IF(@c2 = 0, 'ALTER TABLE `road_maintenance_actions` ADD COLUMN `scheduled_date` VARCHAR(32) NULL AFTER `assigned_engineer_code`', 'SELECT 1');
PREPARE p2 FROM @s2; EXECUTE p2; DEALLOCATE PREPARE p2;

SET @c3 := (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'road_maintenance_actions' AND COLUMN_NAME = 'evidence_original_key');
SET @s3 := IF(@c3 = 0, 'ALTER TABLE `road_maintenance_actions` ADD COLUMN `evidence_original_key` VARCHAR(255) NULL AFTER `inspection_notes`', 'SELECT 1');
PREPARE p3 FROM @s3; EXECUTE p3; DEALLOCATE PREPARE p3;

SET @c4 := (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'road_maintenance_actions' AND COLUMN_NAME = 'evidence_redacted_key');
SET @s4 := IF(@c4 = 0, 'ALTER TABLE `road_maintenance_actions` ADD COLUMN `evidence_redacted_key` VARCHAR(255) NULL AFTER `evidence_original_key`', 'SELECT 1');
PREPARE p4 FROM @s4; EXECUTE p4; DEALLOCATE PREPARE p4;

SET @c5 := (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'road_maintenance_actions' AND COLUMN_NAME = 'evidence_privacy_status');
SET @s5 := IF(@c5 = 0, 'ALTER TABLE `road_maintenance_actions` ADD COLUMN `evidence_privacy_status` VARCHAR(32) NULL AFTER `evidence_redacted_key`', 'SELECT 1');
PREPARE p5 FROM @s5; EXECUTE p5; DEALLOCATE PREPARE p5;
