-- SRAMS Phase 1 - Level 3: Initial MySQL Schema Migration
-- Safely creates `srams_db` and core registration tables without altering unrelated databases.

CREATE DATABASE IF NOT EXISTS `srams_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `srams_db`;

CREATE TABLE IF NOT EXISTS `department_id_counters` (
  `prefix` VARCHAR(16) NOT NULL,
  `last_serial` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`prefix`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `departments` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `department_id` VARCHAR(32) NOT NULL,
  `department_name` VARCHAR(150) NOT NULL,
  `department_name_key` VARCHAR(150) NOT NULL,
  `department_head` VARCHAR(100) NOT NULL,
  `official_email` VARCHAR(254) NOT NULL,
  `contact_number` VARCHAR(20) NOT NULL,
  `state_code` VARCHAR(8) NOT NULL,
  `state_name` VARCHAR(100) NOT NULL,
  `district_id` VARCHAR(16) NOT NULL,
  `district_name` VARCHAR(100) NOT NULL,
  `governing_body_id` VARCHAR(32) NOT NULL,
  `governing_body_name` VARCHAR(200) NOT NULL,
  `governing_body_type` VARCHAR(40) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `status` VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_departments_department_id` (`department_id`),
  UNIQUE KEY `uq_departments_official_email` (`official_email`),
  UNIQUE KEY `uq_departments_body_name` (`governing_body_id`, `department_name_key`),
  KEY `ix_departments_state_district` (`state_code`, `district_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `administrators` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `administration_id` VARCHAR(32) NOT NULL,
  `department_id` VARCHAR(32) NOT NULL,
  `admin_number` INT NOT NULL,
  `role` VARCHAR(20) NOT NULL,
  `status` VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_administrators_administration_id` (`administration_id`),
  UNIQUE KEY `uq_administrators_dept_number` (`department_id`, `admin_number`),
  KEY `ix_administrators_department_id` (`department_id`),
  CONSTRAINT `ck_administrators_number` CHECK (`admin_number` BETWEEN 1 AND 4),
  CONSTRAINT `fk_administrators_department_id`
    FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
