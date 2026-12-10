-- SRAMS Phase 2: Road Inspection & Photographic Evidence Tables
-- Preserves all existing departments, administrators, sessions, and engineers records untouched.

USE `srams_db`;

CREATE TABLE IF NOT EXISTS `inspection_id_counters` (
  `department_id` VARCHAR(32) NOT NULL,
  `last_sequence` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`department_id`),
  CONSTRAINT `fk_insp_counter_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `inspections` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `inspection_id` VARCHAR(32) NOT NULL,
  `department_id` VARCHAR(32) NOT NULL,
  `engineer_id` VARCHAR(32) NOT NULL,
  `status` VARCHAR(16) NOT NULL DEFAULT 'DRAFT',
  `initiated_at` DATETIME NOT NULL,
  `submitted_at` DATETIME NULL DEFAULT NULL,
  `road_id` VARCHAR(64) NULL DEFAULT NULL,
  `road_name` VARCHAR(150) NULL DEFAULT NULL,
  `road_location` VARCHAR(255) NULL DEFAULT NULL,
  `additional_location_details` VARCHAR(500) NULL DEFAULT NULL,
  `is_damage_present` TINYINT(1) NULL DEFAULT NULL,
  `damage_severity` VARCHAR(32) NULL DEFAULT NULL,
  `other_damage_type` VARCHAR(150) NULL DEFAULT NULL,
  `damage_remarks` TEXT NULL DEFAULT NULL,
  `safety_condition` VARCHAR(16) NULL DEFAULT NULL,
  `other_safety_hazard` VARCHAR(150) NULL DEFAULT NULL,
  `safety_remarks` TEXT NULL DEFAULT NULL,
  `proposed_maintenance_action` VARCHAR(80) NULL DEFAULT NULL,
  `other_maintenance_action` VARCHAR(150) NULL DEFAULT NULL,
  `proposed_maintenance_deadline` DATE NULL DEFAULT NULL,
  `maintenance_remarks` TEXT NULL DEFAULT NULL,
  `recommended_priority` VARCHAR(32) NULL DEFAULT NULL,
  `priority_justification` TEXT NULL DEFAULT NULL,
  `calculated_priority` VARCHAR(32) NULL DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_inspections_inspection_id` (`inspection_id`),
  KEY `ix_inspections_department_id` (`department_id`),
  KEY `ix_inspections_engineer_id` (`engineer_id`),
  KEY `ix_inspections_status` (`status`),
  KEY `ix_inspections_dept_status` (`department_id`, `status`),
  KEY `ix_inspections_road_id` (`road_id`),
  CONSTRAINT `fk_inspections_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_inspections_engineer_id`
    FOREIGN KEY (`engineer_id`) REFERENCES `engineers` (`engineer_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `inspection_damage_types` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `inspection_id` VARCHAR(32) NOT NULL,
  `damage_type` VARCHAR(80) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_insp_damage_type` (`inspection_id`, `damage_type`),
  KEY `ix_insp_damage_types_insp_id` (`inspection_id`),
  CONSTRAINT `fk_insp_damage_types_insp_id`
    FOREIGN KEY (`inspection_id`) REFERENCES `inspections` (`inspection_id`)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `inspection_safety_hazards` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `inspection_id` VARCHAR(32) NOT NULL,
  `hazard_type` VARCHAR(80) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_insp_safety_hazard` (`inspection_id`, `hazard_type`),
  KEY `ix_insp_safety_hazards_insp_id` (`inspection_id`),
  CONSTRAINT `fk_insp_safety_hazards_insp_id`
    FOREIGN KEY (`inspection_id`) REFERENCES `inspections` (`inspection_id`)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `inspection_photographs` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `photo_id` VARCHAR(36) NOT NULL,
  `inspection_id` VARCHAR(32) NOT NULL,
  `department_id` VARCHAR(32) NOT NULL,
  `engineer_id` VARCHAR(32) NOT NULL,
  `original_filename` VARCHAR(255) NOT NULL,
  `stored_filename` VARCHAR(255) NOT NULL,
  `mime_type` VARCHAR(64) NOT NULL,
  `file_size_bytes` INT NOT NULL,
  `width` INT NULL DEFAULT NULL,
  `height` INT NULL DEFAULT NULL,
  `display_order` INT NOT NULL DEFAULT 0,
  `uploaded_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_insp_photos_photo_id` (`photo_id`),
  KEY `ix_insp_photos_inspection_id` (`inspection_id`),
  CONSTRAINT `ck_insp_photos_size` CHECK (`file_size_bytes` > 0),
  CONSTRAINT `fk_insp_photos_insp_id`
    FOREIGN KEY (`inspection_id`) REFERENCES `inspections` (`inspection_id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_insp_photos_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_insp_photos_engineer_id`
    FOREIGN KEY (`engineer_id`) REFERENCES `engineers` (`engineer_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
