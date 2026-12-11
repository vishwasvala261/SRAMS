# SRAMS Aiven Data Inventory

Audit date: 2026-12-10 22:35 UTC  
Target: `srams_db`, Aiven MySQL `8.4.13`, TLS `TLS_AES_256_GCM_SHA384`. Counts only; no account, session, or citizen field values exported.

## Exact row counts

| Table | Rows |
|---|---:|
| `admin_regions` | 3 |
| `admin_sessions` | 13 |
| `administrators` | 12 |
| `ai_detection_results` | 0 |
| `assignment_activity_history` | 7 |
| `assignment_id_counters` | 2 |
| `citizen_reports` | 0 |
| `civil_engineers` | 0 |
| `department_id_counters` | 3 |
| `departments` | 3 |
| `engineer_sequence_counters` | 2 |
| `engineer_sessions` | 10 |
| `engineers` | 2 |
| `gis_import_batches` | 0 |
| `gis_source_mappings` | 0 |
| `image_privacy_records` | 0 |
| `inspection_assignments` | 3 |
| `inspection_damage_types` | 6 |
| `inspection_id_counters` | 2 |
| `inspection_photographs` | 18 |
| `inspection_safety_hazards` | 2 |
| `inspections` | 4 |
| `notifications` | 15 |
| `revoked_auth_tokens` | 0 |
| `road_assessments` | 0 |
| `road_maintenance_actions` | 0 |
| `road_segment_relationships` | 0 |
| `road_segment_sources` | 0 |
| `road_segments` | 0 |
| `road_way_metadata` | 0 |

There are 107 total rows across 30 tables. Operational department/admin, engineer, session, assignment, inspection, notification, and photograph records exist.

## Pune GIS availability

| Data area | Rows | Assessment |
|---|---:|---|
| `admin_regions` | 3 | Maharashtra state, Pune district, Pune Municipal Corporation boundary polygons; PMC active and verified. |
| `gis_import_batches` | 0 | No GIS import audit batches. |
| `gis_source_mappings` | 0 | No external source mappings. |
| `road_segments` | 0 | No authoritative road segments or road geometries. |
| `road_segment_sources` | 0 | No road provenance records. |
| `road_way_metadata` | 0 | No road aliases/OSM metadata. |
| `road_segment_relationships` | 0 | No segment lineage records. |
| `road_corridors` | absent | Migration 015 not applied. |

| Region | Type | Activation | Verification | SRID | Geometry | Validity | Batch ID |
|---|---|---|---|---:|---|---|---|
| Maharashtra | state | partial | verified | 4326 | POLYGON | valid | NULL |
| Pune | district | partial | verified | 4326 | POLYGON | valid | NULL |
| Pune Municipal Corporation | municipality | active | verified | 4326 | POLYGON | valid | NULL |

Stored boundary bounds span longitude 72.6–80.9 and latitude 15.6–22.1. Boundary polygons do not mean Pune road assets are loaded. `admin_regions` has 0 non-null import-batch links although `gis_import_batches` is empty.

## Duplicate and relationship review

Duplicate group checks: `[{"key": "admin_regions(type,name_key)", "duplicate_groups": 0}, {"key": "departments(municipal_body_key)", "duplicate_groups": 0}, {"key": "inspection_assignments(active_road_key)", "duplicate_groups": 0}, {"key": "inspections(inspection_id)", "duplicate_groups": 0}, {"key": "inspections(submitted_assignment_key)", "duplicate_groups": 0}]` for region natural key, department municipal key, active assignment key, inspection ID, and submitted assignment key. No duplicate groups were observed in the inspected records; database unique indexes constrain keys where defined. No road/corridor duplicates exist because there are no road rows and the corridor table is absent.

Schema-level relationship anomaly: `inspections.assignment_id` has two FKs to the same referenced key; this is redundant constraint metadata, not proof of duplicate records. Existing FK constraints cover populated relational links.

## Data risks

Aiven is not the earlier local MySQL snapshot. It contains 3 administrative boundaries but no Pune road network, import history, or corridor records. Existing portal and inspection data are populated, so any prior assumption that the four portal tables are empty is false. Preserve this data; no import or schema change was performed.
