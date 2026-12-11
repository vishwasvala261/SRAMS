-- Migration 019: YOLOv8n Road Damage Assessment & Multi-Image Persistence
-- Additive, non-destructive extension of `ai_detection_results` to store per-image
-- attachment linkage, road-segment linkage, GPS coordinates, bounding-box area percentage,
-- visual extent classification (Small/Medium/Large), and heuristic severity score.

ALTER TABLE ai_detection_results
  ADD COLUMN attachment_id VARCHAR(36) NULL AFTER report_id,
  ADD COLUMN image_location VARCHAR(255) NULL AFTER attachment_id,
  ADD COLUMN segment_id VARCHAR(36) NULL AFTER image_location,
  ADD COLUMN latitude DOUBLE NULL AFTER segment_id,
  ADD COLUMN longitude DOUBLE NULL AFTER latitude,
  ADD COLUMN class_id INT NULL AFTER damage_type,
  ADD COLUMN area_percentage FLOAT NULL AFTER bounding_box,
  ADD COLUMN extent VARCHAR(16) NULL AFTER area_percentage,
  ADD COLUMN severity_score FLOAT NULL AFTER extent,
  ADD KEY ix_ai_detection_results_attachment (attachment_id),
  ADD KEY ix_ai_detection_results_segment (segment_id);
