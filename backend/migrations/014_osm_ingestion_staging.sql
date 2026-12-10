-- Migration 008: Additive, independently reversible staging & checkpoint tables
-- for hosted OSM API GeoParquet national road ingestion (Gate E+ when approved).
-- Preserves all existing road_segments, road_segment_sources, road_way_metadata,
-- admin_regions, assessments, reports, and D:\ external InnoDB tablespaces.

CREATE TABLE IF NOT EXISTS osm_ingestion_batches (
  batch_key VARCHAR(64) NOT NULL,
  import_batch_id VARCHAR(36) NOT NULL,
  provider VARCHAR(32) NOT NULL DEFAULT 'ohsome_v2',
  snapshot_timestamp VARCHAR(64) NOT NULL,
  highway_filter TEXT NOT NULL,
  grid_step_deg DOUBLE NOT NULL,
  status VARCHAR(24) NOT NULL DEFAULT 'initialized',
  total_cells INT NOT NULL DEFAULT 0,
  completed_cells INT NOT NULL DEFAULT 0,
  empty_cells INT NOT NULL DEFAULT 0,
  failed_cells INT NOT NULL DEFAULT 0,
  subdivided_cells INT NOT NULL DEFAULT 0,
  notes TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (batch_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS osm_ingestion_cells (
  cell_id VARCHAR(64) NOT NULL,
  batch_key VARCHAR(64) NOT NULL,
  parent_cell_id VARCHAR(64) NULL,
  depth INT NOT NULL DEFAULT 0,
  min_lon DOUBLE NOT NULL,
  min_lat DOUBLE NOT NULL,
  max_lon DOUBLE NOT NULL,
  max_lat DOUBLE NOT NULL,
  state_hint VARCHAR(128) NULL,
  status VARCHAR(24) NOT NULL DEFAULT 'pending',
  extracted_rows INT NOT NULL DEFAULT 0,
  valid_ways INT NOT NULL DEFAULT 0,
  duplicate_ways INT NOT NULL DEFAULT 0,
  rejected_ways INT NOT NULL DEFAULT 0,
  lifecycle_skipped INT NOT NULL DEFAULT 0,
  attempts INT NOT NULL DEFAULT 0,
  last_error TEXT NULL,
  processed_at DATETIME NULL,
  PRIMARY KEY (batch_key, cell_id),
  KEY ix_osm_ingestion_cells_status (batch_key, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS osm_staged_ways (
  batch_key VARCHAR(64) NOT NULL,
  osm_type VARCHAR(16) NOT NULL DEFAULT 'way',
  osm_id BIGINT NOT NULL,
  source_cell_id VARCHAR(64) NOT NULL,
  edit_timestamp VARCHAR(64) NULL,
  osm_version INT NULL,
  minor_version INT NULL,
  highway VARCHAR(64) NOT NULL,
  network_layer VARCHAR(24) NOT NULL,
  validation_status VARCHAR(24) NOT NULL DEFAULT 'valid',
  rejection_reason VARCHAR(128) NULL,
  wkt_geometry LONGTEXT NOT NULL,
  min_lon DOUBLE NOT NULL,
  min_lat DOUBLE NOT NULL,
  max_lon DOUBLE NOT NULL,
  max_lat DOUBLE NOT NULL,
  raw_tags_json LONGTEXT NOT NULL,
  promoted_at DATETIME NULL,
  PRIMARY KEY (batch_key, osm_type, osm_id),
  KEY ix_osm_staged_ways_status (batch_key, validation_status, promoted_at),
  KEY ix_osm_staged_ways_highway (batch_key, highway)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
