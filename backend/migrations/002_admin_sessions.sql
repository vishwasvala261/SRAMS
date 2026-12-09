-- SRAMS Phase 1 - Level 4: Server-Side Administration Sessions Table
-- Preserves all existing Level 3 departments and administrators records untouched.

USE `srams_db`;

CREATE TABLE IF NOT EXISTS `admin_sessions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `session_token_hash` VARCHAR(64) NOT NULL,
  `csrf_token` VARCHAR(64) NOT NULL,
  `department_id` VARCHAR(32) NOT NULL,
  `administration_id` VARCHAR(32) NOT NULL,
  `created_at` DATETIME NOT NULL,
  `expires_at` DATETIME NOT NULL,
  `revoked_at` DATETIME NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_admin_sessions_token_hash` (`session_token_hash`),
  KEY `ix_admin_sessions_admin_id` (`administration_id`),
  KEY `ix_admin_sessions_expires_at` (`expires_at`),
  CONSTRAINT `fk_admin_sessions_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_admin_sessions_administration_id`
    FOREIGN KEY (`administration_id`) REFERENCES `administrators` (`administration_id`)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
