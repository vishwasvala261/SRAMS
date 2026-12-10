-- SRAMS Maintenance Work-Order Assignment & Inspection Evidence Columns (MySQL 8.0 - Safe & Additive)
-- Modifies ONLY the small `road_maintenance_actions` operational table (never `road_segments`,
-- `admin_regions`, `citizen_reports`, or external D:\ InnoDB tablespaces).

USE `srams_db`;

ALTER TABLE `road_maintenance_actions`
  ADD COLUMN `assigned_engineer_code` VARCHAR(32) NULL AFTER `department_id`,
  ADD COLUMN `scheduled_date` VARCHAR(32) NULL AFTER `assigned_engineer_code`,
  ADD COLUMN `evidence_original_key` VARCHAR(255) NULL AFTER `inspection_notes`,
  ADD COLUMN `evidence_redacted_key` VARCHAR(255) NULL AFTER `evidence_original_key`,
  ADD COLUMN `evidence_privacy_status` VARCHAR(32) NULL AFTER `evidence_redacted_key`;
