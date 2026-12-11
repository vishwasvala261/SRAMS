-- SRAMS Role Workflows, Engineering Inspections & Token Revocation Schema (MySQL 8.0 - Safe & Additive)
-- Strictly additive: creates three small operational tables without altering any existing
-- road_segments, admin_regions, road_segment_sources, departments, or D:\ external tablespaces.

USE `srams_db`;

CREATE TABLE IF NOT EXISTS `revoked_auth_tokens` (
  `jti` VARCHAR(64) NOT NULL,
  `token_subject` VARCHAR(128) NOT NULL,
  `role_type` VARCHAR(32) NOT NULL,
  `expires_at` DATETIME NOT NULL,
  `revoked_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`jti`),
  KEY `ix_revoked_tokens_expires` (`expires_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `civil_engineers` (
  `engineer_id` VARCHAR(36) NOT NULL,
  `engineer_code` VARCHAR(32) NOT NULL,
  `department_id` VARCHAR(32) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `email` VARCHAR(254) NOT NULL,
  `designation` VARCHAR(100) NOT NULL DEFAULT 'Municipal Civil Engineer',
  `password_hash` VARCHAR(255) NOT NULL,
  `assigned_region_ids_json` TEXT NOT NULL,
  `status` VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`engineer_id`),
  UNIQUE KEY `uq_civil_engineers_code` (`engineer_code`),
  UNIQUE KEY `uq_civil_engineers_email` (`email`),
  KEY `ix_civil_engineers_dept` (`department_id`),
  CONSTRAINT `fk_civil_engineers_dept`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `road_maintenance_actions` (
  `action_id` VARCHAR(36) NOT NULL,
  `segment_id` VARCHAR(36) NOT NULL,
  `actor_role` VARCHAR(32) NOT NULL,
  `actor_id` VARCHAR(64) NOT NULL,
  `department_id` VARCHAR(32) NULL,
  `previous_condition` VARCHAR(16) NULL,
  `new_condition` VARCHAR(16) NOT NULL,
  `previous_priority` VARCHAR(24) NULL,
  `new_priority` VARCHAR(24) NOT NULL,
  `work_status` VARCHAR(32) NOT NULL DEFAULT 'reported',
  `inspection_notes` TEXT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`action_id`),
  KEY `ix_road_maint_segment` (`segment_id`),
  KEY `ix_road_maint_status` (`work_status`),
  CONSTRAINT `fk_road_maint_segment`
    FOREIGN KEY (`segment_id`) REFERENCES `road_segments` (`segment_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
