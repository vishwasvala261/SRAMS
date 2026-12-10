-- Prevent duplicate municipal body registration within the same state and district.
-- Normalizes municipal body name via `governing_body_name_key` (lowercase, trimmed, collapsed spaces).

USE `srams_db`;

ALTER TABLE `departments`
  ADD COLUMN `governing_body_name_key` VARCHAR(200) NOT NULL DEFAULT '' AFTER `governing_body_name`;

UPDATE `departments`
SET `governing_body_name_key` = LOWER(TRIM(`governing_body_name`))
WHERE `governing_body_name_key` = '';

ALTER TABLE `departments`
  ADD UNIQUE KEY `uq_departments_municipal_body` (
    `state_code`,
    `district_id`,
    `governing_body_type`,
    `governing_body_name_key`
  );
