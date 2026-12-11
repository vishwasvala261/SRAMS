# SRAMS Aiven Schema Audit

Audit date: 2026-12-10 22:35 UTC  
Read-only mode: each DB connection set session transaction read-only; only `SELECT`/`INFORMATION_SCHEMA` queries followed.

## Connection identity

- Configured backend endpoint: Aiven `mysql-22f1fd88-srams.b.aivencloud.com:28296`.
- Schema `srams_db`; MySQL `8.4.13`; server instance `mysql-22f1fd88-1`:28296.
- User `avnadmin@%` (credential omitted); TLS cipher `TLS_AES_256_GCM_SHA384`.
- CA is loaded from `DB_SSL_CA`. `DB_MIGRATION_ENABLED=false`.
- `SRAMS_AUTO_SCHEMA_BOOTSTRAP` is unset; `backend/run.py` defaults it to `1`, so explicitly set it to `0` before launching any backend process.
- Database engine routing is centralized through `backend/app/config.py` and `backend/app/database.py`; current backend configuration resolves to Aiven. `config.py` retains a `127.0.0.1` fallback if DB environment settings are absent. No application route has a separate hard-coded local MySQL connection. The OSM `StagingStore` accepts a separate CLI URL and calls `create_all`; its default is isolated staging storage. Do not point it at Aiven as part of this audit.
- Schema set returned by INFORMATION_SCHEMA: `defaultdb`, `information_schema`, `mysql`, `performance_schema`, `srams_db`, `sys`. SRAMS tables were inventoried only in `srams_db`.
- No migration/version ledger table found. Migration state is inferred from schema objects.

## Table inventory and exact row counts

| Table | Rows | Collation | Engine |
|---|---:|---|---|
| `admin_regions` | 3 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `admin_sessions` | 13 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `administrators` | 12 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `ai_detection_results` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `assignment_activity_history` | 7 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `assignment_id_counters` | 2 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `citizen_reports` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `civil_engineers` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `department_id_counters` | 3 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `departments` | 3 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `engineer_sequence_counters` | 2 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `engineer_sessions` | 10 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `engineers` | 2 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `gis_import_batches` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `gis_source_mappings` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `image_privacy_records` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `inspection_assignments` | 3 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `inspection_damage_types` | 6 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `inspection_id_counters` | 2 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `inspection_photographs` | 18 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `inspection_safety_hazards` | 2 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `inspections` | 4 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `notifications` | 15 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `revoked_auth_tokens` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `road_assessments` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `road_maintenance_actions` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `road_segment_relationships` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `road_segment_sources` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `road_segments` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |
| `road_way_metadata` | 0 | `utf8mb4_0900_ai_ci` | `InnoDB` |

All 30 tables use `utf8mb4_0900_ai_ci`.

## Columns (type and nullability)

| Table | Columns, in live ordinal order |
|---|---|
| `admin_regions` | `region_id` varchar(36) NOT NULL; `name` varchar(200) NOT NULL; `name_key` varchar(200) NOT NULL; `region_type` varchar(32) NOT NULL; `admin_level` int NULL; `parent_region_id` varchar(36) NULL; `country_code` varchar(8) NOT NULL; `osm_relation_id` bigint NULL; `lgd_code` varchar(32) NULL; `lgd_match_status` varchar(24) NOT NULL; `geometry` geometry NOT NULL; `min_lon` double NOT NULL; `min_lat` double NOT NULL; `max_lon` double NOT NULL; `max_lat` double NOT NULL; `source` varchar(64) NOT NULL; `verification_status` varchar(24) NOT NULL; `activation_status` varchar(24) NOT NULL; `activated_at` datetime NULL; `import_batch_id` varchar(36) NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED; `updated_at` datetime NOT NULL; DEFAULT_GENERATED |
| `admin_sessions` | `id` int NOT NULL; auto_increment; `session_token_hash` varchar(64) NOT NULL; `csrf_token` varchar(64) NOT NULL; `department_id` varchar(32) NOT NULL; `administration_id` varchar(32) NOT NULL; `created_at` datetime NOT NULL; `expires_at` datetime NOT NULL; `revoked_at` datetime NULL |
| `administrators` | `id` int NOT NULL; auto_increment; `administration_id` varchar(32) NOT NULL; `department_id` varchar(32) NOT NULL; `admin_number` int NOT NULL; `role` varchar(20) NOT NULL; `status` varchar(16) NOT NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED |
| `ai_detection_results` | `detection_id` varchar(36) NOT NULL; `report_id` varchar(36) NOT NULL; `damage_type` varchar(64) NOT NULL; `severity` varchar(32) NOT NULL; `confidence` float NOT NULL; `bounding_box` text NULL; `model_version` varchar(32) NOT NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED |
| `assignment_activity_history` | `id` int NOT NULL; auto_increment; `activity_id` varchar(36) NOT NULL; `assignment_id` varchar(32) NOT NULL; `actor_type` varchar(16) NOT NULL; `actor_id` varchar(32) NOT NULL; `actor_name` varchar(120) NULL; `action_type` varchar(40) NOT NULL; `summary` varchar(255) NOT NULL; `old_values` json NULL; `new_values` json NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED |
| `assignment_id_counters` | `department_id` varchar(32) NOT NULL; `last_sequence` int NOT NULL |
| `citizen_reports` | `report_id` varchar(36) NOT NULL; `segment_id` varchar(36) NULL; `latitude` double NOT NULL; `longitude` double NOT NULL; `location_accuracy_m` float NULL; `camera_bearing_deg` float NULL; `captured_at` datetime NULL; `submitted_at` datetime NOT NULL; DEFAULT_GENERATED; `original_image_storage_key` varchar(255) NULL; `processed_image_storage_key` varchar(255) NULL; `perceptual_hash` varchar(64) NULL; `processing_status` varchar(32) NOT NULL; `matching_status` varchar(32) NOT NULL; `match_distance_m` float NULL; `duplicate_group_id` varchar(36) NULL; `duplicate_of_report_id` varchar(36) NULL; `privacy_status` varchar(32) NOT NULL; `description` text NULL |
| `civil_engineers` | `engineer_id` varchar(36) NOT NULL; `engineer_code` varchar(32) NOT NULL; `department_id` varchar(32) NOT NULL; `full_name` varchar(120) NOT NULL; `email` varchar(254) NOT NULL; `designation` varchar(100) NOT NULL; `password_hash` varchar(255) NOT NULL; `assigned_region_ids_json` text NOT NULL; `status` varchar(16) NOT NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED; `updated_at` datetime NOT NULL; DEFAULT_GENERATED |
| `department_id_counters` | `prefix` varchar(16) NOT NULL; `last_serial` int NOT NULL |
| `departments` | `id` int NOT NULL; auto_increment; `department_id` varchar(32) NOT NULL; `department_name` varchar(150) NOT NULL; `department_name_key` varchar(150) NOT NULL; `department_head` varchar(100) NOT NULL; `official_email` varchar(254) NOT NULL; `contact_number` varchar(20) NOT NULL; `state_code` varchar(8) NOT NULL; `state_name` varchar(100) NOT NULL; `district_id` varchar(16) NOT NULL; `district_name` varchar(100) NOT NULL; `governing_body_id` varchar(32) NOT NULL; `governing_body_name` varchar(200) NOT NULL; `governing_body_name_key` varchar(200) NOT NULL; `governing_body_type` varchar(40) NOT NULL; `password_hash` varchar(255) NOT NULL; `status` varchar(16) NOT NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED; `updated_at` datetime NOT NULL; DEFAULT_GENERATED |
| `engineer_sequence_counters` | `department_id` varchar(32) NOT NULL; `last_sequence` int NOT NULL |
| `engineer_sessions` | `id` int NOT NULL; auto_increment; `session_token_hash` varchar(64) NOT NULL; `csrf_token` varchar(64) NOT NULL; `department_id` varchar(32) NOT NULL; `engineer_id` varchar(32) NOT NULL; `created_at` datetime NOT NULL; `expires_at` datetime NOT NULL; `revoked_at` datetime NULL |
| `engineers` | `id` int NOT NULL; auto_increment; `engineer_id` varchar(32) NOT NULL; `department_id` varchar(32) NOT NULL; `department_sequence` int NOT NULL; `full_name` varchar(120) NOT NULL; `date_of_birth` date NOT NULL; `mobile_number` varchar(20) NOT NULL; `email` varchar(254) NOT NULL; `qualification` varchar(150) NOT NULL; `other_qualification` varchar(150) NULL; `joining_date` date NOT NULL; `state_code` varchar(8) NOT NULL; `state_name` varchar(100) NOT NULL; `district_id` varchar(16) NOT NULL; `district_name` varchar(100) NOT NULL; `created_by_admin_id` varchar(32) NOT NULL; `password_hash` varchar(255) NOT NULL; `status` varchar(16) NOT NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED; `updated_at` datetime NOT NULL; DEFAULT_GENERATED |
| `gis_import_batches` | `import_batch_id` varchar(36) NOT NULL; `source` varchar(64) NOT NULL; `source_url` varchar(500) NULL; `source_version` varchar(128) NULL; `file_checksum` varchar(128) NULL; `file_size_bytes` bigint NULL; `region_id` varchar(36) NULL; `partition_key` varchar(64) NULL; `processing_status` varchar(32) NOT NULL; `total_objects` bigint NOT NULL; `inserted_count` bigint NOT NULL; `updated_count` bigint NOT NULL; `archived_count` bigint NOT NULL; `error_count` bigint NOT NULL; `checkpoint_json` text NULL; `notes` text NULL; `start_time` datetime NOT NULL; DEFAULT_GENERATED; `completion_time` datetime NULL |
| `gis_source_mappings` | `mapping_id` varchar(36) NOT NULL; `entity_type` varchar(32) NOT NULL; `srams_id` varchar(36) NOT NULL; `source_system` varchar(32) NOT NULL; `external_id` varchar(64) NOT NULL; `verification_status` varchar(24) NOT NULL; `metadata_json` text NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED; `updated_at` datetime NOT NULL; DEFAULT_GENERATED |
| `image_privacy_records` | `privacy_record_id` varchar(36) NOT NULL; `report_id` varchar(36) NOT NULL; `processor_version` varchar(32) NOT NULL; `faces_detected` int NOT NULL; `plates_detected` int NOT NULL; `redaction_applied` tinyint(1) NOT NULL; `status` varchar(32) NOT NULL; `original_key` varchar(255) NULL; `redacted_key` varchar(255) NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED |
| `inspection_assignments` | `id` int NOT NULL; auto_increment; `assignment_id` varchar(32) NOT NULL; `department_id` varchar(32) NOT NULL; `road_id` varchar(64) NOT NULL; `normalized_road_id` varchar(64) NOT NULL; `road_name` varchar(150) NOT NULL; `location` varchar(255) NOT NULL; `assigned_engineer_id` varchar(32) NOT NULL; `created_by_admin_id` varchar(32) NOT NULL; `deadline` datetime NOT NULL; `status` varchar(16) NOT NULL; `active_road_key` varchar(64) NULL; `started_at` datetime NULL; `completed_at` datetime NULL; `completed_report_id` varchar(32) NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED; `updated_at` datetime NOT NULL; DEFAULT_GENERATED |
| `inspection_damage_types` | `id` int NOT NULL; auto_increment; `inspection_id` varchar(32) NOT NULL; `damage_type` varchar(80) NOT NULL |
| `inspection_id_counters` | `department_id` varchar(32) NOT NULL; `last_sequence` int NOT NULL |
| `inspection_photographs` | `id` int NOT NULL; auto_increment; `photo_id` varchar(36) NOT NULL; `inspection_id` varchar(32) NOT NULL; `department_id` varchar(32) NOT NULL; `engineer_id` varchar(32) NOT NULL; `original_filename` varchar(255) NOT NULL; `stored_filename` varchar(255) NOT NULL; `mime_type` varchar(64) NOT NULL; `file_size_bytes` int NOT NULL; `width` int NULL; `height` int NULL; `display_order` int NOT NULL; `uploaded_at` datetime NOT NULL; DEFAULT_GENERATED |
| `inspection_safety_hazards` | `id` int NOT NULL; auto_increment; `inspection_id` varchar(32) NOT NULL; `hazard_type` varchar(80) NOT NULL |
| `inspections` | `id` int NOT NULL; auto_increment; `inspection_id` varchar(32) NOT NULL; `assignment_id` varchar(32) NULL; `submitted_assignment_key` varchar(32) NULL; `department_id` varchar(32) NOT NULL; `engineer_id` varchar(32) NOT NULL; `status` varchar(16) NOT NULL; `initiated_at` datetime NOT NULL; `submitted_at` datetime NULL; `road_id` varchar(64) NULL; `road_name` varchar(150) NULL; `road_location` varchar(255) NULL; `additional_location_details` varchar(500) NULL; `is_damage_present` tinyint(1) NULL; `damage_severity` varchar(32) NULL; `other_damage_type` varchar(150) NULL; `damage_remarks` text NULL; `safety_condition` varchar(16) NULL; `other_safety_hazard` varchar(150) NULL; `safety_remarks` text NULL; `proposed_maintenance_action` varchar(80) NULL; `other_maintenance_action` varchar(150) NULL; `proposed_maintenance_deadline` date NULL; `maintenance_remarks` text NULL; `recommended_priority` varchar(32) NULL; `priority_justification` text NULL; `calculated_priority` varchar(32) NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED; `updated_at` datetime NOT NULL; DEFAULT_GENERATED |
| `notifications` | `id` int NOT NULL; auto_increment; `notification_id` varchar(36) NOT NULL; `department_id` varchar(32) NOT NULL; `recipient_type` varchar(16) NOT NULL; `recipient_id` varchar(32) NOT NULL; `assignment_id` varchar(32) NULL; `related_inspection_id` varchar(32) NULL; `notification_type` varchar(48) NOT NULL; `title` varchar(160) NOT NULL; `message` text NOT NULL; `action_url` varchar(255) NULL; `is_read` tinyint(1) NOT NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED; `read_at` datetime NULL |
| `revoked_auth_tokens` | `jti` varchar(64) NOT NULL; `token_subject` varchar(128) NOT NULL; `role_type` varchar(32) NOT NULL; `expires_at` datetime NOT NULL; `revoked_at` datetime NOT NULL; DEFAULT_GENERATED |
| `road_assessments` | `assessment_id` varchar(36) NOT NULL; `segment_id` varchar(36) NOT NULL; `condition` varchar(16) NOT NULL; `assessment_status` varchar(32) NOT NULL; `evidence_count` int NOT NULL; `unique_damage_count` int NOT NULL; `priority_score` float NULL; `maintenance_priority` varchar(24) NOT NULL; `algorithm_version` varchar(32) NOT NULL; `assessed_at` datetime NOT NULL; DEFAULT_GENERATED |
| `road_maintenance_actions` | `action_id` varchar(36) NOT NULL; `segment_id` varchar(36) NOT NULL; `actor_role` varchar(32) NOT NULL; `actor_id` varchar(64) NOT NULL; `department_id` varchar(32) NULL; `assigned_engineer_code` varchar(32) NULL; `scheduled_date` varchar(32) NULL; `previous_condition` varchar(16) NULL; `new_condition` varchar(16) NOT NULL; `previous_priority` varchar(24) NULL; `new_priority` varchar(24) NOT NULL; `work_status` varchar(32) NOT NULL; `inspection_notes` text NULL; `evidence_original_key` varchar(255) NULL; `evidence_redacted_key` varchar(255) NULL; `evidence_privacy_status` varchar(32) NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED |
| `road_segment_relationships` | `relationship_id` varchar(36) NOT NULL; `old_segment_id` varchar(36) NOT NULL; `new_segment_id` varchar(36) NOT NULL; `relationship_type` varchar(32) NOT NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED |
| `road_segment_sources` | `source_id` varchar(36) NOT NULL; `segment_id` varchar(36) NOT NULL; `source_type` varchar(32) NOT NULL; `osm_way_id` bigint NOT NULL; `start_node_id` bigint NULL; `end_node_id` bigint NULL; `node_ids_json` text NULL; `raw_tags_json` text NULL; `import_batch_id` varchar(36) NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED |
| `road_segments` | `segment_id` varchar(36) NOT NULL; `segment_key` varchar(64) NOT NULL; `road_name` varchar(255) NULL; `road_ref` varchar(64) NULL; `osm_way_ids` text NOT NULL; `primary_osm_way_id` bigint NOT NULL; `highway` varchar(40) NOT NULL; `network_layer` varchar(24) NOT NULL; `surface` varchar(64) NULL; `smoothness` varchar(64) NULL; `width_m` float NULL; `lanes` int NULL; `maxspeed` varchar(32) NULL; `oneway` varchar(16) NULL; `access` varchar(64) NULL; `bridge` varchar(32) NULL; `tunnel` varchar(32) NULL; `layer` int NULL; `service_type` varchar(64) NULL; `geometry` geometry NOT NULL; `min_lon` double NOT NULL; `min_lat` double NOT NULL; `max_lon` double NOT NULL; `max_lat` double NOT NULL; `segment_length_m` double NOT NULL; `country_code` varchar(8) NOT NULL; `country_region_id` varchar(36) NULL; `state_region_id` varchar(36) NULL; `district_region_id` varchar(36) NULL; `subdistrict_region_id` varchar(36) NULL; `municipality_region_id` varchar(36) NULL; `condition` varchar(16) NOT NULL; `assessment_status` varchar(32) NOT NULL; `report_count` int NOT NULL; `last_assessed_at` datetime NULL; `maintenance_priority_score` float NULL; `maintenance_priority` varchar(24) NOT NULL; `geometry_version` int NOT NULL; `import_batch_id` varchar(36) NULL; `active` tinyint(1) NOT NULL; `created_at` datetime NOT NULL; DEFAULT_GENERATED; `updated_at` datetime NOT NULL; DEFAULT_GENERATED |
| `road_way_metadata` | `osm_way_id` bigint NOT NULL; `name` varchar(255) NULL; `name_en` varchar(255) NULL; `name_mr` varchar(255) NULL; `official_name` varchar(255) NULL; `alt_name` varchar(255) NULL; `alt_name_mr` varchar(255) NULL; `short_name` varchar(255) NULL; `loc_name` varchar(255) NULL; `old_name` varchar(255) NULL; `raw_ref` varchar(128) NULL; `ref_old` varchar(128) NULL; `int_ref` varchar(128) NULL; `normalized_refs` varchar(255) NULL; `normalized_aliases` text NULL; `search_text` text NOT NULL; `extra_tags_json` text NULL; `updated_at` datetime NOT NULL; DEFAULT_GENERATED |

## Indexes

| Table | Index | Kind | Ordered columns |
|---|---|---|---|
| `admin_regions` | `import_batch_id` | nonunique BTREE | `import_batch_id` |
| `admin_regions` | `ix_admin_regions_activation` | nonunique BTREE | `activation_status` |
| `admin_regions` | `ix_admin_regions_bbox` | nonunique BTREE | `min_lon`, `max_lon`, `min_lat`, `max_lat` |
| `admin_regions` | `ix_admin_regions_lgd_code` | nonunique BTREE | `lgd_code` |
| `admin_regions` | `ix_admin_regions_name_key` | nonunique BTREE | `name_key` |
| `admin_regions` | `ix_admin_regions_parent` | nonunique BTREE | `parent_region_id` |
| `admin_regions` | `ix_admin_regions_type` | nonunique BTREE | `region_type` |
| `admin_regions` | `PRIMARY` | UNIQUE BTREE | `region_id` |
| `admin_regions` | `sx_admin_regions_geometry` | nonunique SPATIAL | `geometry(32)` |
| `admin_regions` | `uq_admin_regions_osm_relation_id` | UNIQUE BTREE | `osm_relation_id` |
| `admin_sessions` | `department_id` | nonunique BTREE | `department_id` |
| `admin_sessions` | `ix_admin_sessions_admin_id` | nonunique BTREE | `administration_id` |
| `admin_sessions` | `ix_admin_sessions_expires_at` | nonunique BTREE | `expires_at` |
| `admin_sessions` | `PRIMARY` | UNIQUE BTREE | `id` |
| `admin_sessions` | `uq_admin_sessions_token_hash` | UNIQUE BTREE | `session_token_hash` |
| `administrators` | `ix_administrators_department_id` | nonunique BTREE | `department_id` |
| `administrators` | `PRIMARY` | UNIQUE BTREE | `id` |
| `administrators` | `uq_administrators_administration_id` | UNIQUE BTREE | `administration_id` |
| `administrators` | `uq_administrators_dept_number` | UNIQUE BTREE | `department_id`, `admin_number` |
| `ai_detection_results` | `ix_ai_detection_results_report` | nonunique BTREE | `report_id` |
| `ai_detection_results` | `PRIMARY` | UNIQUE BTREE | `detection_id` |
| `assignment_activity_history` | `ix_assignment_activity_assignment_id` | nonunique BTREE | `assignment_id`, `created_at` |
| `assignment_activity_history` | `PRIMARY` | UNIQUE BTREE | `id` |
| `assignment_activity_history` | `uq_assignment_activity_id` | UNIQUE BTREE | `activity_id` |
| `assignment_id_counters` | `PRIMARY` | UNIQUE BTREE | `department_id` |
| `citizen_reports` | `duplicate_of_report_id` | nonunique BTREE | `duplicate_of_report_id` |
| `citizen_reports` | `ix_citizen_reports_duplicate_group` | nonunique BTREE | `duplicate_group_id` |
| `citizen_reports` | `ix_citizen_reports_lat_lon` | nonunique BTREE | `latitude`, `longitude` |
| `citizen_reports` | `ix_citizen_reports_segment` | nonunique BTREE | `segment_id` |
| `citizen_reports` | `PRIMARY` | UNIQUE BTREE | `report_id` |
| `civil_engineers` | `ix_civil_engineers_dept` | nonunique BTREE | `department_id` |
| `civil_engineers` | `PRIMARY` | UNIQUE BTREE | `engineer_id` |
| `civil_engineers` | `uq_civil_engineers_code` | UNIQUE BTREE | `engineer_code` |
| `civil_engineers` | `uq_civil_engineers_email` | UNIQUE BTREE | `email` |
| `department_id_counters` | `PRIMARY` | UNIQUE BTREE | `prefix` |
| `departments` | `ix_departments_state_district` | nonunique BTREE | `state_code`, `district_id` |
| `departments` | `PRIMARY` | UNIQUE BTREE | `id` |
| `departments` | `uq_departments_body_name` | UNIQUE BTREE | `governing_body_id`, `department_name_key` |
| `departments` | `uq_departments_department_id` | UNIQUE BTREE | `department_id` |
| `departments` | `uq_departments_municipal_body` | UNIQUE BTREE | `state_code`, `district_id`, `governing_body_type`, `governing_body_name_key` |
| `departments` | `uq_departments_official_email` | UNIQUE BTREE | `official_email` |
| `engineer_sequence_counters` | `PRIMARY` | UNIQUE BTREE | `department_id` |
| `engineer_sessions` | `department_id` | nonunique BTREE | `department_id` |
| `engineer_sessions` | `ix_engineer_sessions_engineer_id` | nonunique BTREE | `engineer_id` |
| `engineer_sessions` | `ix_engineer_sessions_expires_at` | nonunique BTREE | `expires_at` |
| `engineer_sessions` | `PRIMARY` | UNIQUE BTREE | `id` |
| `engineer_sessions` | `uq_engineer_sessions_token_hash` | UNIQUE BTREE | `session_token_hash` |
| `engineers` | `created_by_admin_id` | nonunique BTREE | `created_by_admin_id` |
| `engineers` | `ix_engineers_department_id` | nonunique BTREE | `department_id` |
| `engineers` | `PRIMARY` | UNIQUE BTREE | `id` |
| `engineers` | `uq_engineers_dept_sequence` | UNIQUE BTREE | `department_id`, `department_sequence` |
| `engineers` | `uq_engineers_email` | UNIQUE BTREE | `email` |
| `engineers` | `uq_engineers_engineer_id` | UNIQUE BTREE | `engineer_id` |
| `gis_import_batches` | `ix_gis_import_batches_partition` | nonunique BTREE | `partition_key` |
| `gis_import_batches` | `ix_gis_import_batches_status` | nonunique BTREE | `processing_status` |
| `gis_import_batches` | `PRIMARY` | UNIQUE BTREE | `import_batch_id` |
| `gis_source_mappings` | `ix_gis_source_mappings_srams` | nonunique BTREE | `srams_id` |
| `gis_source_mappings` | `PRIMARY` | UNIQUE BTREE | `mapping_id` |
| `gis_source_mappings` | `uq_gis_source_mapping_ext` | UNIQUE BTREE | `entity_type`, `source_system`, `external_id` |
| `image_privacy_records` | `ix_image_privacy_records_report` | nonunique BTREE | `report_id` |
| `image_privacy_records` | `PRIMARY` | UNIQUE BTREE | `privacy_record_id` |
| `inspection_assignments` | `created_by_admin_id` | nonunique BTREE | `created_by_admin_id` |
| `inspection_assignments` | `ix_assignments_deadline` | nonunique BTREE | `deadline` |
| `inspection_assignments` | `ix_assignments_department_id` | nonunique BTREE | `department_id` |
| `inspection_assignments` | `ix_assignments_dept_status_deadline` | nonunique BTREE | `department_id`, `status`, `deadline` |
| `inspection_assignments` | `ix_assignments_engineer_id` | nonunique BTREE | `assigned_engineer_id` |
| `inspection_assignments` | `ix_assignments_road_id` | nonunique BTREE | `normalized_road_id` |
| `inspection_assignments` | `ix_assignments_status` | nonunique BTREE | `status` |
| `inspection_assignments` | `PRIMARY` | UNIQUE BTREE | `id` |
| `inspection_assignments` | `uq_assignments_active_road_key` | UNIQUE BTREE | `active_road_key` |
| `inspection_assignments` | `uq_assignments_assignment_id` | UNIQUE BTREE | `assignment_id` |
| `inspection_assignments` | `uq_assignments_completed_report_id` | UNIQUE BTREE | `completed_report_id` |
| `inspection_damage_types` | `ix_insp_damage_types_insp_id` | nonunique BTREE | `inspection_id` |
| `inspection_damage_types` | `PRIMARY` | UNIQUE BTREE | `id` |
| `inspection_damage_types` | `uq_insp_damage_type` | UNIQUE BTREE | `inspection_id`, `damage_type` |
| `inspection_id_counters` | `PRIMARY` | UNIQUE BTREE | `department_id` |
| `inspection_photographs` | `department_id` | nonunique BTREE | `department_id` |
| `inspection_photographs` | `engineer_id` | nonunique BTREE | `engineer_id` |
| `inspection_photographs` | `ix_insp_photos_inspection_id` | nonunique BTREE | `inspection_id` |
| `inspection_photographs` | `PRIMARY` | UNIQUE BTREE | `id` |
| `inspection_photographs` | `uq_insp_photos_photo_id` | UNIQUE BTREE | `photo_id` |
| `inspection_safety_hazards` | `ix_insp_safety_hazards_insp_id` | nonunique BTREE | `inspection_id` |
| `inspection_safety_hazards` | `PRIMARY` | UNIQUE BTREE | `id` |
| `inspection_safety_hazards` | `uq_insp_safety_hazard` | UNIQUE BTREE | `inspection_id`, `hazard_type` |
| `inspections` | `ix_inspections_assignment_id` | nonunique BTREE | `assignment_id` |
| `inspections` | `ix_inspections_department_id` | nonunique BTREE | `department_id` |
| `inspections` | `ix_inspections_dept_status` | nonunique BTREE | `department_id`, `status` |
| `inspections` | `ix_inspections_engineer_id` | nonunique BTREE | `engineer_id` |
| `inspections` | `ix_inspections_road_id` | nonunique BTREE | `road_id` |
| `inspections` | `ix_inspections_status` | nonunique BTREE | `status` |
| `inspections` | `PRIMARY` | UNIQUE BTREE | `id` |
| `inspections` | `uq_inspections_inspection_id` | UNIQUE BTREE | `inspection_id` |
| `inspections` | `uq_inspections_submitted_assignment` | UNIQUE BTREE | `submitted_assignment_key` |
| `notifications` | `ix_notifications_assignment_id` | nonunique BTREE | `assignment_id` |
| `notifications` | `ix_notifications_department_id` | nonunique BTREE | `department_id` |
| `notifications` | `ix_notifications_recipient` | nonunique BTREE | `recipient_type`, `recipient_id`, `is_read`, `created_at` |
| `notifications` | `PRIMARY` | UNIQUE BTREE | `id` |
| `notifications` | `uq_notifications_notification_id` | UNIQUE BTREE | `notification_id` |
| `revoked_auth_tokens` | `ix_revoked_tokens_expires` | nonunique BTREE | `expires_at` |
| `revoked_auth_tokens` | `PRIMARY` | UNIQUE BTREE | `jti` |
| `road_assessments` | `ix_road_assessments_assessed_at` | nonunique BTREE | `assessed_at` |
| `road_assessments` | `ix_road_assessments_segment` | nonunique BTREE | `segment_id` |
| `road_assessments` | `PRIMARY` | UNIQUE BTREE | `assessment_id` |
| `road_maintenance_actions` | `ix_road_maint_segment` | nonunique BTREE | `segment_id` |
| `road_maintenance_actions` | `ix_road_maint_status` | nonunique BTREE | `work_status` |
| `road_maintenance_actions` | `PRIMARY` | UNIQUE BTREE | `action_id` |
| `road_segment_relationships` | `ix_road_segment_rel_new` | nonunique BTREE | `new_segment_id` |
| `road_segment_relationships` | `ix_road_segment_rel_old` | nonunique BTREE | `old_segment_id` |
| `road_segment_relationships` | `PRIMARY` | UNIQUE BTREE | `relationship_id` |
| `road_segment_sources` | `import_batch_id` | nonunique BTREE | `import_batch_id` |
| `road_segment_sources` | `ix_road_segment_sources_segment` | nonunique BTREE | `segment_id` |
| `road_segment_sources` | `ix_road_segment_sources_way` | nonunique BTREE | `osm_way_id` |
| `road_segment_sources` | `PRIMARY` | UNIQUE BTREE | `source_id` |
| `road_segments` | `country_region_id` | nonunique BTREE | `country_region_id` |
| `road_segments` | `import_batch_id` | nonunique BTREE | `import_batch_id` |
| `road_segments` | `ix_road_segments_active` | nonunique BTREE | `active` |
| `road_segments` | `ix_road_segments_bbox` | nonunique BTREE | `min_lon`, `max_lon`, `min_lat`, `max_lat` |
| `road_segments` | `ix_road_segments_condition` | nonunique BTREE | `condition` |
| `road_segments` | `ix_road_segments_district` | nonunique BTREE | `district_region_id` |
| `road_segments` | `ix_road_segments_highway` | nonunique BTREE | `highway` |
| `road_segments` | `ix_road_segments_layer` | nonunique BTREE | `network_layer` |
| `road_segments` | `ix_road_segments_municipality` | nonunique BTREE | `municipality_region_id` |
| `road_segments` | `ix_road_segments_primary_way` | nonunique BTREE | `primary_osm_way_id` |
| `road_segments` | `ix_road_segments_priority` | nonunique BTREE | `maintenance_priority` |
| `road_segments` | `ix_road_segments_road_name` | nonunique BTREE | `road_name` |
| `road_segments` | `ix_road_segments_state` | nonunique BTREE | `state_region_id` |
| `road_segments` | `PRIMARY` | UNIQUE BTREE | `segment_id` |
| `road_segments` | `subdistrict_region_id` | nonunique BTREE | `subdistrict_region_id` |
| `road_segments` | `sx_road_segments_geometry` | nonunique SPATIAL | `geometry(32)` |
| `road_segments` | `uq_road_segments_segment_key` | UNIQUE BTREE | `segment_key` |
| `road_way_metadata` | `ix_road_way_metadata_alt_name` | nonunique BTREE | `alt_name` |
| `road_way_metadata` | `ix_road_way_metadata_name` | nonunique BTREE | `name` |
| `road_way_metadata` | `ix_road_way_metadata_norm_refs` | nonunique BTREE | `normalized_refs` |
| `road_way_metadata` | `ix_road_way_metadata_raw_ref` | nonunique BTREE | `raw_ref` |
| `road_way_metadata` | `PRIMARY` | UNIQUE BTREE | `osm_way_id` |

## Foreign keys

| Table | Constraint | Local columns | Referenced key | Delete / update |
|---|---|---|---|---|
| `admin_regions` | `admin_regions_ibfk_1` | parent_region_id | `admin_regions`(region_id) | NO ACTION / NO ACTION |
| `admin_regions` | `admin_regions_ibfk_2` | import_batch_id | `gis_import_batches`(import_batch_id) | NO ACTION / NO ACTION |
| `admin_sessions` | `admin_sessions_ibfk_1` | department_id | `departments`(department_id) | CASCADE / CASCADE |
| `admin_sessions` | `admin_sessions_ibfk_2` | administration_id | `administrators`(administration_id) | CASCADE / CASCADE |
| `administrators` | `administrators_ibfk_1` | department_id | `departments`(department_id) | RESTRICT / CASCADE |
| `ai_detection_results` | `ai_detection_results_ibfk_1` | report_id | `citizen_reports`(report_id) | NO ACTION / NO ACTION |
| `assignment_activity_history` | `assignment_activity_history_ibfk_1` | assignment_id | `inspection_assignments`(assignment_id) | CASCADE / CASCADE |
| `assignment_id_counters` | `assignment_id_counters_ibfk_1` | department_id | `departments`(department_id) | RESTRICT / CASCADE |
| `citizen_reports` | `citizen_reports_ibfk_1` | segment_id | `road_segments`(segment_id) | NO ACTION / NO ACTION |
| `citizen_reports` | `citizen_reports_ibfk_2` | duplicate_of_report_id | `citizen_reports`(report_id) | NO ACTION / NO ACTION |
| `civil_engineers` | `civil_engineers_ibfk_1` | department_id | `departments`(department_id) | RESTRICT / CASCADE |
| `engineer_sequence_counters` | `engineer_sequence_counters_ibfk_1` | department_id | `departments`(department_id) | RESTRICT / CASCADE |
| `engineer_sessions` | `engineer_sessions_ibfk_1` | department_id | `departments`(department_id) | CASCADE / CASCADE |
| `engineer_sessions` | `engineer_sessions_ibfk_2` | engineer_id | `engineers`(engineer_id) | CASCADE / CASCADE |
| `engineers` | `engineers_ibfk_1` | department_id | `departments`(department_id) | RESTRICT / CASCADE |
| `engineers` | `engineers_ibfk_2` | created_by_admin_id | `administrators`(administration_id) | RESTRICT / CASCADE |
| `image_privacy_records` | `image_privacy_records_ibfk_1` | report_id | `citizen_reports`(report_id) | NO ACTION / NO ACTION |
| `inspection_assignments` | `inspection_assignments_ibfk_1` | department_id | `departments`(department_id) | RESTRICT / CASCADE |
| `inspection_assignments` | `inspection_assignments_ibfk_2` | assigned_engineer_id | `engineers`(engineer_id) | RESTRICT / CASCADE |
| `inspection_assignments` | `inspection_assignments_ibfk_3` | created_by_admin_id | `administrators`(administration_id) | RESTRICT / CASCADE |
| `inspection_damage_types` | `inspection_damage_types_ibfk_1` | inspection_id | `inspections`(inspection_id) | CASCADE / CASCADE |
| `inspection_id_counters` | `inspection_id_counters_ibfk_1` | department_id | `departments`(department_id) | RESTRICT / CASCADE |
| `inspection_photographs` | `inspection_photographs_ibfk_1` | inspection_id | `inspections`(inspection_id) | CASCADE / CASCADE |
| `inspection_photographs` | `inspection_photographs_ibfk_2` | department_id | `departments`(department_id) | RESTRICT / CASCADE |
| `inspection_photographs` | `inspection_photographs_ibfk_3` | engineer_id | `engineers`(engineer_id) | RESTRICT / CASCADE |
| `inspection_safety_hazards` | `inspection_safety_hazards_ibfk_1` | inspection_id | `inspections`(inspection_id) | CASCADE / CASCADE |
| `inspections` | `fk_inspections_assignment_id` | assignment_id | `inspection_assignments`(assignment_id) | SET NULL / CASCADE |
| `inspections` | `inspections_ibfk_1` | assignment_id | `inspection_assignments`(assignment_id) | SET NULL / CASCADE |
| `inspections` | `inspections_ibfk_2` | department_id | `departments`(department_id) | RESTRICT / CASCADE |
| `inspections` | `inspections_ibfk_3` | engineer_id | `engineers`(engineer_id) | RESTRICT / CASCADE |
| `notifications` | `notifications_ibfk_1` | department_id | `departments`(department_id) | RESTRICT / CASCADE |
| `notifications` | `notifications_ibfk_2` | assignment_id | `inspection_assignments`(assignment_id) | SET NULL / CASCADE |
| `road_assessments` | `road_assessments_ibfk_1` | segment_id | `road_segments`(segment_id) | NO ACTION / NO ACTION |
| `road_maintenance_actions` | `road_maintenance_actions_ibfk_1` | segment_id | `road_segments`(segment_id) | RESTRICT / CASCADE |
| `road_segment_relationships` | `road_segment_relationships_ibfk_1` | old_segment_id | `road_segments`(segment_id) | NO ACTION / NO ACTION |
| `road_segment_relationships` | `road_segment_relationships_ibfk_2` | new_segment_id | `road_segments`(segment_id) | NO ACTION / NO ACTION |
| `road_segment_sources` | `road_segment_sources_ibfk_1` | segment_id | `road_segments`(segment_id) | NO ACTION / NO ACTION |
| `road_segment_sources` | `road_segment_sources_ibfk_2` | import_batch_id | `gis_import_batches`(import_batch_id) | NO ACTION / NO ACTION |
| `road_segments` | `road_segments_ibfk_1` | country_region_id | `admin_regions`(region_id) | NO ACTION / NO ACTION |
| `road_segments` | `road_segments_ibfk_2` | state_region_id | `admin_regions`(region_id) | NO ACTION / NO ACTION |
| `road_segments` | `road_segments_ibfk_3` | district_region_id | `admin_regions`(region_id) | NO ACTION / NO ACTION |
| `road_segments` | `road_segments_ibfk_4` | subdistrict_region_id | `admin_regions`(region_id) | NO ACTION / NO ACTION |
| `road_segments` | `road_segments_ibfk_5` | municipality_region_id | `admin_regions`(region_id) | NO ACTION / NO ACTION |
| `road_segments` | `road_segments_ibfk_6` | import_batch_id | `gis_import_batches`(import_batch_id) | NO ACTION / NO ACTION |

`inspections.assignment_id` has two FK constraints to `inspection_assignments.assignment_id`; see migration gap report.

## Spatial metadata

| Table | Column | SRS ID | Geometry type |
|---|---|---:|---|
| `admin_regions` | `geometry` | 4326 | geometry |
| `road_segments` | `geometry` | 4326 | geometry |

`admin_regions` has 3 geometries; all 3 are valid and SRID 4326. No road geometry rows exist.

## ORM model comparison

SQLAlchemy models declare 31 tables. Live schema is missing: `road_corridors`. Model-declared columns missing from existing tables: `{"inspection_assignments": ["admin_region_id", "admin_region_name", "latitude", "location_match_status", "location_source", "longitude", "match_distance_m", "road_segment_id"], "inspections": ["admin_region_id", "admin_region_name", "latitude", "location_match_status", "location_source", "longitude", "match_distance_m", "road_segment_id"], "road_corridors": ["active", "country_region_id", "created_at", "district_region_id", "external_road_id", "geometry", "max_lat", "max_lon", "min_lat", "min_lon", "municipality_region_id", "region_id", "road_code", "road_id", "road_name", "road_name_gu", "road_name_mr", "road_type", "source_system", "state_region_id", "subdistrict_region_id", "updated_at"], "road_segments": ["road_id"]}`. No extra live columns were found on model tables. Reflected nonspatial types/nullability produced no mismatch; MySQL geometry is validated separately through `ST_GEOMETRY_COLUMNS`. Missing objects correspond to migrations 015 and 016; 016 needs separate approval.

See `SRAMS_AIVEN_MIGRATION_GAP_REPORT.md` for the migration-by-migration comparison and readiness decision.
