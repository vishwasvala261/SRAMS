-- SRAMS Phase 2: Civil Engineer Accounts Table
-- Preserves all existing departments, administrators, and admin_sessions records untouched.

USE `srams_db`;

CREATE TABLE IF NOT EXISTS `engineers` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `engineer_id` VARCHAR(32) NOT NULL,
  `department_id` VARCHAR(32) NOT NULL,
  `department_sequence` INT NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `date_of_birth` DATE NOT NULL,
  `mobile_number` VARCHAR(20) NOT NULL,
  `email` VARCHAR(254) NOT NULL,
  `qualification` VARCHAR(150) NOT NULL,
  `joining_date` DATE NOT NULL,
  `state_code` VARCHAR(8) NOT NULL,
  `state_name` VARCHAR(100) NOT NULL,
  `district_id` VARCHAR(16) NOT NULL,
  `district_name` VARCHAR(100) NOT NULL,
  `created_by_admin_id` VARCHAR(32) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `status` VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_engineers_engineer_id` (`engineer_id`),
  UNIQUE KEY `uq_engineers_email` (`email`),
  UNIQUE KEY `uq_engineers_dept_sequence` (`department_id`, `department_sequence`),
  KEY `ix_engineers_department_id` (`department_id`),
  CONSTRAINT `ck_engineers_dept_sequence` CHECK (`department_sequence` >= 1),
  CONSTRAINT `fk_engineers_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_engineers_created_by_admin_id`
    FOREIGN KEY (`created_by_admin_id`) REFERENCES `administrators` (`administration_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
