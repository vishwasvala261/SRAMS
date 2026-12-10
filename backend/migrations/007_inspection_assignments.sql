-- SRAMS Administration <-> Engineer Inspection Scheduling, Notifications, and Activity History
-- Idempotent, non-destructive migration preserving all existing departments, administrators, engineers, and inspections.

USE `srams_db`;

CREATE TABLE IF NOT EXISTS `assignment_id_counters` (
  `department_id` VARCHAR(32) NOT NULL,
  `last_sequence` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`department_id`),
  CONSTRAINT `fk_asgn_counter_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `inspection_assignments` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `assignment_id` VARCHAR(32) NOT NULL,
  `department_id` VARCHAR(32) NOT NULL,
  `road_id` VARCHAR(64) NOT NULL,
  `normalized_road_id` VARCHAR(64) NOT NULL,
  `road_name` VARCHAR(150) NOT NULL,
  `location` VARCHAR(255) NOT NULL,
  `assigned_engineer_id` VARCHAR(32) NOT NULL,
  `created_by_admin_id` VARCHAR(32) NOT NULL,
  `deadline` DATETIME NOT NULL,
  `status` VARCHAR(16) NOT NULL DEFAULT 'Pending',
  `active_road_key` VARCHAR(64) NULL DEFAULT NULL,
  `started_at` DATETIME NULL DEFAULT NULL,
  `completed_at` DATETIME NULL DEFAULT NULL,
  `completed_report_id` VARCHAR(32) NULL DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_assignments_assignment_id` (`assignment_id`),
  UNIQUE KEY `uq_assignments_active_road_key` (`active_road_key`),
  UNIQUE KEY `uq_assignments_completed_report_id` (`completed_report_id`),
  KEY `ix_assignments_department_id` (`department_id`),
  KEY `ix_assignments_engineer_id` (`assigned_engineer_id`),
  KEY `ix_assignments_road_id` (`normalized_road_id`),
  KEY `ix_assignments_status` (`status`),
  KEY `ix_assignments_deadline` (`deadline`),
  KEY `ix_assignments_dept_status_deadline` (`department_id`, `status`, `deadline`),
  CONSTRAINT `fk_assignments_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_assignments_engineer_id`
    FOREIGN KEY (`assigned_engineer_id`) REFERENCES `engineers` (`engineer_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_assignments_admin_id`
    FOREIGN KEY (`created_by_admin_id`) REFERENCES `administrators` (`administration_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `notifications` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `notification_id` VARCHAR(36) NOT NULL,
  `department_id` VARCHAR(32) NOT NULL,
  `recipient_type` VARCHAR(16) NOT NULL,
  `recipient_id` VARCHAR(32) NOT NULL,
  `assignment_id` VARCHAR(32) NULL DEFAULT NULL,
  `related_inspection_id` VARCHAR(32) NULL DEFAULT NULL,
  `notification_type` VARCHAR(48) NOT NULL,
  `title` VARCHAR(160) NOT NULL,
  `message` TEXT NOT NULL,
  `action_url` VARCHAR(255) NULL DEFAULT NULL,
  `is_read` TINYINT(1) NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `read_at` DATETIME NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_notifications_notification_id` (`notification_id`),
  KEY `ix_notifications_recipient` (`recipient_type`, `recipient_id`, `is_read`, `created_at`),
  KEY `ix_notifications_department_id` (`department_id`),
  KEY `ix_notifications_assignment_id` (`assignment_id`),
  CONSTRAINT `fk_notifications_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_notifications_assignment_id`
    FOREIGN KEY (`assignment_id`) REFERENCES `inspection_assignments` (`assignment_id`)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `assignment_activity_history` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `activity_id` VARCHAR(36) NOT NULL,
  `assignment_id` VARCHAR(32) NOT NULL,
  `actor_type` VARCHAR(16) NOT NULL,
  `actor_id` VARCHAR(32) NOT NULL,
  `actor_name` VARCHAR(120) NULL DEFAULT NULL,
  `action_type` VARCHAR(40) NOT NULL,
  `summary` VARCHAR(255) NOT NULL,
  `old_values` JSON NULL DEFAULT NULL,
  `new_values` JSON NULL DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_assignment_activity_id` (`activity_id`),
  KEY `ix_assignment_activity_assignment_id` (`assignment_id`, `created_at`),
  CONSTRAINT `fk_assignment_activity_assignment_id`
    FOREIGN KEY (`assignment_id`) REFERENCES `inspection_assignments` (`assignment_id`)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Extend existing inspections table with nullable assignment_id and submitted_assignment_key (run safely via init_db.py if already present)
ALTER TABLE `inspections`
  ADD COLUMN `assignment_id` VARCHAR(32) NULL DEFAULT NULL AFTER `inspection_id`,
  ADD COLUMN `submitted_assignment_key` VARCHAR(32) NULL DEFAULT NULL AFTER `assignment_id`,
  ADD UNIQUE KEY `uq_inspections_submitted_assignment` (`submitted_assignment_key`),
  ADD KEY `ix_inspections_assignment_id` (`assignment_id`),
  ADD CONSTRAINT `fk_inspections_assignment_id`
    FOREIGN KEY (`assignment_id`) REFERENCES `inspection_assignments` (`assignment_id`)
    ON DELETE SET NULL ON UPDATE CASCADE;
