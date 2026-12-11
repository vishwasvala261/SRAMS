-- Migration 018: Citizen Database Module
-- Additive, non-destructive schema migration for Citizen accounts, sessions,
-- complaint metadata extensions on `citizen_reports`, attachments, status history,
-- comments, and citizen notifications.
--
-- Preconditions: Migrations 001..017 applied; verified backup taken.
-- Never drops or truncates existing tables or deletes existing rows.

-- 1. Citizen Accounts
CREATE TABLE IF NOT EXISTS citizens (
  citizen_id VARCHAR(36) NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(254) NOT NULL,
  mobile_number VARCHAR(20) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  account_status VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (citizen_id),
  UNIQUE KEY uq_citizens_email (email),
  KEY ix_citizens_status (account_status),
  KEY ix_citizens_mobile (mobile_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2. Citizen Server-Side Sessions
CREATE TABLE IF NOT EXISTS citizen_sessions (
  id INT NOT NULL AUTO_INCREMENT,
  session_token_hash VARCHAR(64) NOT NULL,
  csrf_token VARCHAR(64) NOT NULL,
  citizen_id VARCHAR(36) NOT NULL,
  created_at DATETIME NOT NULL,
  expires_at DATETIME NOT NULL,
  revoked_at DATETIME NULL DEFAULT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_citizen_sessions_token_hash (session_token_hash),
  KEY ix_citizen_sessions_citizen_id (citizen_id),
  KEY ix_citizen_sessions_expires_at (expires_at),
  CONSTRAINT fk_citizen_sessions_citizen
    FOREIGN KEY (citizen_id) REFERENCES citizens (citizen_id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3. Extend existing `citizen_reports` table for registered citizen complaints & road_id
ALTER TABLE citizen_reports
  ADD COLUMN citizen_id VARCHAR(36) NULL AFTER report_id,
  ADD COLUMN road_id VARCHAR(36) NULL AFTER segment_id,
  ADD COLUMN title VARCHAR(200) NULL AFTER description,
  ADD COLUMN category VARCHAR(64) NULL AFTER title,
  ADD COLUMN complaint_status VARCHAR(32) NOT NULL DEFAULT 'SUBMITTED' AFTER processing_status,
  ADD COLUMN updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP AFTER submitted_at,
  ADD KEY ix_citizen_reports_citizen (citizen_id),
  ADD KEY ix_citizen_reports_road (road_id),
  ADD KEY ix_citizen_reports_complaint_status (complaint_status),
  ADD CONSTRAINT fk_citizen_reports_citizen
    FOREIGN KEY (citizen_id) REFERENCES citizens (citizen_id)
    ON DELETE SET NULL ON UPDATE CASCADE,
  ADD CONSTRAINT fk_citizen_reports_road
    FOREIGN KEY (road_id) REFERENCES road_corridors (road_id)
    ON DELETE SET NULL ON UPDATE CASCADE;

-- 4. Complaint Attachments (file references + metadata; no large blobs in MySQL)
CREATE TABLE IF NOT EXISTS citizen_report_attachments (
  attachment_id VARCHAR(36) NOT NULL,
  report_id VARCHAR(36) NOT NULL,
  file_path VARCHAR(255) NOT NULL,
  original_filename VARCHAR(255) NOT NULL,
  mime_type VARCHAR(64) NOT NULL,
  file_size_bytes INT NOT NULL,
  uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (attachment_id),
  KEY ix_citizen_report_attachments_report (report_id),
  CONSTRAINT fk_citizen_report_attachments_report
    FOREIGN KEY (report_id) REFERENCES citizen_reports (report_id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 5. Complaint Status History
CREATE TABLE IF NOT EXISTS citizen_report_status_history (
  history_id VARCHAR(36) NOT NULL,
  report_id VARCHAR(36) NOT NULL,
  previous_status VARCHAR(32) NULL,
  new_status VARCHAR(32) NOT NULL,
  changed_by_type VARCHAR(16) NOT NULL,
  changed_by_id VARCHAR(64) NOT NULL,
  changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  remarks TEXT NULL,
  PRIMARY KEY (history_id),
  KEY ix_citizen_report_history_report (report_id),
  KEY ix_citizen_report_history_changed_at (changed_at),
  CONSTRAINT fk_citizen_report_history_report
    FOREIGN KEY (report_id) REFERENCES citizen_reports (report_id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 6. Complaint Comments / Responses
CREATE TABLE IF NOT EXISTS citizen_report_comments (
  comment_id VARCHAR(36) NOT NULL,
  report_id VARCHAR(36) NOT NULL,
  author_type VARCHAR(16) NOT NULL,
  author_id VARCHAR(64) NOT NULL,
  author_name VARCHAR(120) NOT NULL,
  message TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (comment_id),
  KEY ix_citizen_report_comments_report (report_id),
  CONSTRAINT fk_citizen_report_comments_report
    FOREIGN KEY (report_id) REFERENCES citizen_reports (report_id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 7. Citizen Notifications
CREATE TABLE IF NOT EXISTS citizen_notifications (
  notification_id VARCHAR(36) NOT NULL,
  citizen_id VARCHAR(36) NOT NULL,
  report_id VARCHAR(36) NULL,
  notification_type VARCHAR(48) NOT NULL,
  title VARCHAR(160) NOT NULL,
  message TEXT NOT NULL,
  action_url VARCHAR(255) NULL,
  is_read TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  read_at DATETIME NULL DEFAULT NULL,
  PRIMARY KEY (notification_id),
  KEY ix_citizen_notifications_citizen_read (citizen_id, is_read, created_at),
  CONSTRAINT fk_citizen_notifications_citizen
    FOREIGN KEY (citizen_id) REFERENCES citizens (citizen_id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_citizen_notifications_report
    FOREIGN KEY (report_id) REFERENCES citizen_reports (report_id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
