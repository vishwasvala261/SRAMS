-- Prevent duplicate municipal body registration within the same state and district (idempotent).
-- Normalizes municipal body name via `governing_body_name_key` (lowercase, trimmed, collapsed spaces).

USE `srams_db`;

SET @col_008_exists := (
  SELECT COUNT(*)
  FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'departments'
    AND COLUMN_NAME = 'governing_body_name_key'
);
SET @sql_008_col := IF(
  @col_008_exists = 0,
  'ALTER TABLE `departments` ADD COLUMN `governing_body_name_key` VARCHAR(200) NOT NULL DEFAULT '''' AFTER `governing_body_name`',
  'SELECT 1'
);
PREPARE stmt_008_col FROM @sql_008_col;
EXECUTE stmt_008_col;
DEALLOCATE PREPARE stmt_008_col;

UPDATE `departments`
SET `governing_body_name_key` = LOWER(TRIM(`governing_body_name`))
WHERE `governing_body_name_key` = '';

SET @idx_008_exists := (
  SELECT COUNT(*)
  FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'departments'
    AND INDEX_NAME = 'uq_departments_municipal_body'
);
SET @sql_008_idx := IF(
  @idx_008_exists = 0,
  'ALTER TABLE `departments` ADD UNIQUE KEY `uq_departments_municipal_body` (`state_code`, `district_id`, `governing_body_type`, `governing_body_name_key`)',
  'SELECT 1'
);
PREPARE stmt_008_idx FROM @sql_008_idx;
EXECUTE stmt_008_idx;
DEALLOCATE PREPARE stmt_008_idx;
