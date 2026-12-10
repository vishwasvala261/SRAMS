-- SRAMS Phase 2: Civil Engineer registration hardening
-- * Adds the optional `other_qualification` column (used when "Other (Specify)" is selected).
-- * Adds the per-department engineer sequence counter (atomic, never reset across years).
-- Existing departments, administrators, sessions and engineer rows are preserved.
-- backend/init_db.py (and backend/run.py on startup) apply the same changes idempotently.

USE `srams_db`;

-- Add the column only if it does not already exist.
SET @col_exists := (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'engineers' AND COLUMN_NAME = 'other_qualification'
);
SET @ddl := IF(@col_exists = 0,
  'ALTER TABLE `engineers` ADD COLUMN `other_qualification` VARCHAR(150) NULL AFTER `qualification`',
  'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

CREATE TABLE IF NOT EXISTS `engineer_sequence_counters` (
  `department_id` VARCHAR(32) NOT NULL,
  `last_sequence` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`department_id`),
  CONSTRAINT `fk_engineer_seq_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Seed counters from any engineers created before the counter existed.
INSERT IGNORE INTO `engineer_sequence_counters` (`department_id`, `last_sequence`)
SELECT `department_id`, MAX(`department_sequence`) FROM `engineers` GROUP BY `department_id`;
