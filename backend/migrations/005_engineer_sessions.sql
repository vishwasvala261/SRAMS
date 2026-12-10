-- SRAMS Phase 2: Server-Side Civil Engineer Sessions Table
-- Preserves all existing departments, administrators, admin_sessions, and engineers records untouched.

USE `srams_db`;

CREATE TABLE IF NOT EXISTS `engineer_sessions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `session_token_hash` VARCHAR(64) NOT NULL,
  `csrf_token` VARCHAR(64) NOT NULL,
  `department_id` VARCHAR(32) NOT NULL,
  `engineer_id` VARCHAR(32) NOT NULL,
  `created_at` DATETIME NOT NULL,
  `expires_at` DATETIME NOT NULL,
  `revoked_at` DATETIME NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_engineer_sessions_token_hash` (`session_token_hash`),
  KEY `ix_engineer_sessions_engineer_id` (`engineer_id`),
  KEY `ix_engineer_sessions_expires_at` (`expires_at`),
  CONSTRAINT `fk_engineer_sessions_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_engineer_sessions_engineer_id`
    FOREIGN KEY (`engineer_id`) REFERENCES `engineers` (`engineer_id`)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
