-- SRAMS Road Metadata & Search Normalization Schema (MySQL 8.0 - Safe & Additive)
-- Preserves all existing road_segments UUIDs, geometries, road_segment_sources mappings,
-- and D:\SRAMS_MYSQL_DATA external tablespaces without rebuilding or copying large tables.

USE `srams_db`;

CREATE TABLE IF NOT EXISTS `road_way_metadata` (
  `osm_way_id` BIGINT NOT NULL,
  `name` VARCHAR(255) NULL,
  `name_en` VARCHAR(255) NULL,
  `name_mr` VARCHAR(255) NULL,
  `official_name` VARCHAR(255) NULL,
  `alt_name` VARCHAR(255) NULL,
  `alt_name_mr` VARCHAR(255) NULL,
  `short_name` VARCHAR(255) NULL,
  `loc_name` VARCHAR(255) NULL,
  `old_name` VARCHAR(255) NULL,
  `raw_ref` VARCHAR(128) NULL,
  `ref_old` VARCHAR(128) NULL,
  `int_ref` VARCHAR(128) NULL,
  `normalized_refs` VARCHAR(255) NULL,
  `normalized_aliases` TEXT NULL,
  `search_text` TEXT NOT NULL,
  `extra_tags_json` TEXT NULL,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`osm_way_id`),
  KEY `ix_road_way_metadata_raw_ref` (`raw_ref`),
  KEY `ix_road_way_metadata_norm_refs` (`normalized_refs`),
  KEY `ix_road_way_metadata_name` (`name`),
  KEY `ix_road_way_metadata_alt_name` (`alt_name`),
  FULLTEXT KEY `ft_road_way_metadata_search` (`search_text`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
