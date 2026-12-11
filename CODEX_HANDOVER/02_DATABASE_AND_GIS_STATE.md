# 02 — Database & GIS State Report (Live MySQL `8.0.46`)

All database observations below were captured **strictly read-only** (`SELECT`, `INFORMATION_SCHEMA`, `inspect_pending_migrations`, `inspect_corridor_backfill_plan`, and HTTP `GET`) against `127.0.0.1:3306` / `srams_db` using `<EDI_1>\env\.env`. Zero DDL or writes were executed.

---

## 1. MySQL Server & Tablespace State (`VERIFIED`)

| Property | Observed Value |
|---|---|
| Host & Port | `127.0.0.1:3306` |
| Database / Schema | `srams_db` (exists) |
| Server Version | MySQL `8.0.46` |
| Schema Default Charset / Collation | `utf8mb4` / `utf8mb4_unicode_ci` |
| `innodb_file_per_table` | `1` |
| `innodb_directories` | `D:/SRAMS_MYSQL_DATA` (`<configured-external-tablespace>\srams_db` external InnoDB data dir) |
| Server `datadir` | `<MySQL-data-directory>\MySQL Server 8.0\Data\` |
| Existing Table Count | `17` tables |
| Aiven Cloud MySQL Status | DNS resolves `mysql-22f1fd88-srams.b.aivencloud.com` (`157.230.122.113`), **no** port, credentials, or `ca.pem` exist anywhere in repo or `<EDI_1>\env\` -> `UNKNOWN` / unreachable without credentials. Local MySQL `8.0.46` is the configured active DB. |

---

## 2. Live `srams_db` Table Inventory, Row Counts & Collations (`VERIFIED`)

### Present Tables (`17`)

| Table Name | Row Count | Table / Key Collation | Domain |
|---|---:|---|---|
| `admin_regions` | `7,719` | `utf8mb4_unicode_ci` | National hierarchical administrative polygons (India, states, UTs, districts, subdistricts, municipalities) |
| `road_segments` | `132,307` | `utf8mb4_unicode_ci` | `<= 100 m` segmented Pune motorable roads (**lacks `road_id` FK column until `015` runs**) |
| `road_segment_sources` | `132,307` | `utf8mb4_unicode_ci` | OSM way / node provenance per segment |
| `road_way_metadata` | `5,670` | `utf8mb4_unicode_ci` | Multilingual road aliases (`name:en`, `name:mr`, `alt_name`, refs) |
| `gis_import_batches` | `2` | `utf8mb4_unicode_ci` | Batch run audit (`india_latest:boundaries` + `region:pune-pmc`) |
| `gis_source_mappings` | `2` | `utf8mb4_unicode_ci` | Verified source mappings (`pmc-final-prabhag-rachna-2022` & `pune-pmc`) |
| `departments` | `0` | **`utf8mb4_0900_ai_ci` (MISMATCH)** | Municipal departments (empty; lacks `governing_body_name_key` from `008`) |
| `department_id_counters` | `0` | **`utf8mb4_0900_ai_ci` (MISMATCH)** | Atomic department ID prefix counter (empty) |
| `administrators` | `0` | **`utf8mb4_0900_ai_ci` (MISMATCH)** | Department admin accounts (empty) |
| `civil_engineers` | `0` | **`utf8mb4_0900_ai_ci` (MISMATCH)** | GIS civil engineer accounts (empty) |
| `revoked_auth_tokens` | `0` | `utf8mb4_unicode_ci` | JWT revocation denylist (`012`) |
| `road_assessments` | `0` | `utf8mb4_unicode_ci` | Segment RHI / assessment history (`009`) |
| `road_maintenance_actions` | `0` | `utf8mb4_unicode_ci` | Engineer inspection & work-order audit log (`012`/`013`) |
| `road_segment_relationships` | `0` | `utf8mb4_unicode_ci` | Spatial/topological segment links (`009`) |
| `citizen_reports` | `0` | `utf8mb4_unicode_ci` | Citizen report GPS & metadata (`009`) |
| `ai_detection_results` | `0` | `utf8mb4_unicode_ci` | Citizen tags + AI YOLOv8 bounding-box detections (`009`) |
| `image_privacy_records` | `0` | `utf8mb4_unicode_ci` | Fail-closed face/plate redaction audit records (`009`) |

---

## 3. Migration Audit (`001`–`015`) Against Live `srams_db` (`VERIFIED`)

| Migration File | Status on Live `srams_db` | Details / Missing Elements / Risks |
|---|---|---|
| `001_initial_schema.sql` | **PARTIAL / COLLATED WRONG** | Tables exist (`0` rows), but currently collated `utf8mb4_0900_ai_ci` instead of `utf8mb4_unicode_ci`. |
| `002_admin_sessions.sql` | **NOT APPLIED** | Table `admin_sessions` is **missing**. SQL declares `utf8mb4_unicode_ci` FK to `departments` & `administrators` -> fails `ERROR 3780` unless those empty tables convert to `utf8mb4_unicode_ci` first. |
| `003_engineers.sql` | **NOT APPLIED** | Table `engineers` is **missing**. Collation depends on `departments` & `administrators`. |
| `004_engineer_registration_hardening.sql` | **NOT APPLIED** | Table `engineer_sequence_counters` & column `engineers.other_qualification` **missing** (requires `003`). |
| `005_engineer_sessions.sql` | **NOT APPLIED** | Table `engineer_sessions` is **missing** (requires `003`). |
| `006_inspections.sql` | **NOT APPLIED** | All `5` tables (`inspection_id_counters`, `inspections`, `inspection_damage_types`, `inspection_safety_hazards`, `inspection_photographs`) are **missing**. |
| `007_inspection_assignments.sql` | **NOT APPLIED** | All `4` tables (`assignment_id_counters`, `inspection_assignments`, `notifications`, `assignment_activity_history`) + `inspections.assignment_id` & `submitted_assignment_key` are **missing**. (SQL script itself was repaired on disk to be idempotent.) |
| `008_unique_municipal_body.sql` | **NOT APPLIED** | Column `departments.governing_body_name_key` & index `uq_departments_municipal_body` are **missing**. (SQL script was repaired on disk to be idempotent.) |
| `009_national_gis_schema.sql` | **APPLIED** | All `10` GIS tables created in `utf8mb4_unicode_ci` with spatial indexes. |
| `010_regional_activation.sql` | **PARTIAL / SUPERSEDED BY `009`** | Core activation columns exist in `admin_regions` and PMC is `active`. *(Confirm statements or rely on `009` schema before re-running `010` blindly.)* |
| `011_road_search_metadata.sql` | **APPLIED** | `road_way_metadata` exists with `5,670` rows. |
| `012_roles_inspections_and_tokens.sql` | **APPLIED** | Tables `revoked_auth_tokens`, `civil_engineers`, `road_maintenance_actions` exist (`civil_engineers` created on `0900_ai_ci`; SQL file on disk repaired to `utf8mb4_unicode_ci`). |
| `013_maintenance_evidence_and_assignments.sql` | **UNKNOWN / NEEDS COLUMN CHECK** | Repair made SQL script idempotent on disk. (`road_maintenance_actions` table exists; verify columns `assigned_engineer_code`, `scheduled_date`, `evidence_*` before DDL.) |
| `014_osm_ingestion_staging.sql` | **NOT APPLIED** | All `3` staging tables (`osm_ingestion_batches`, `osm_ingestion_cells`, `osm_staged_ways`) are **missing**. |
| `015_road_corridors.sql` | **NOT APPLIED** | Table `road_corridors` & column `road_segments.road_id` FK (`fk_road_segments_road_corridor`) are **missing**. SQL file on disk repaired to `utf8mb4_unicode_ci` to match `admin_regions` and `road_segments`. |

**Critical Pre-Migration Warning on `backend/init_db.py` (`apply_incremental_migrations`):**
Do **NOT** mix raw `.sql` migrations blindly with `init_db.py` without converting the `4` empty portal tables (`departments`, `department_id_counters`, `administrators`, `civil_engineers`) to `utf8mb4_unicode_ci` first; once converted, both `002`–`008` and `014`–`015` (all specifying `utf8mb4_unicode_ci` or matching `srams_db` default `utf8mb4_unicode_ci`) will align cleanly without MySQL `ERROR 3780`.

---

## 4. Spatial Reference System, Segmentation & Pune GIS Data (`VERIFIED`)

* **Spatial Columns (`information_schema.ST_GEOMETRY_COLUMNS`):**
  * `admin_regions.geometry`: `SRS_ID = 4326` (WGS84), `SPATIAL KEY sx_admin_regions_geometry`.
  * `road_segments.geometry`: `SRS_ID = 4326` (WGS84), `SPATIAL KEY sx_road_segments_geometry`.
* **Administrative Region Hierarchy (`7,719` rows in `admin_regions`):**
  * `country` (inactive): `1`
  * `state` (inactive): `28`
  * `union_territory` (inactive): `8`
  * `district` (inactive): `789`
  * `subdistrict` (inactive): `6,627`
  * `municipality` (inactive): `265`
  * `municipality` (**active**): **`1`** -> `region_id = e4e01bd6-d38c-4336-b773-7e127167eac9` (`Pune Municipal Corporation`, `name_key = punemunicipalcorporation`, `verification_status = verified`, `activation_status = active`, `activated_at = 2026-12-08 23:28:04`).
* **Pune Segmented Road Network (`132,307` rows in `road_segments`):**
  * Active segments: `132,307` across `53,574` distinct `primary_osm_way_id` values; network layer `100%` `motorable`.
  * Segment length (UTM projected metric split, `max_segment_length_m = 100.0`): **Min `0.461 m`**, **Max `99.993 m`**, **Average `53.25 m`**, **Total `7,045.36 km`**.
  * Current condition / status / priority: `100%` (`132,307` segments) at `grey` / `unverified` / `unassessed` (awaiting citizen reports + engineer inspections).
  * Top highway classes: `residential` (`73,044`), `service` (`33,383`), `tertiary` (`10,779`), `primary` (`4,597`), `secondary` (`4,329`), `trunk` (`3,795`), `living_street` (`1,364`), `unclassified` (`549`), `trunk_link` (`224`), `primary_link` (`97`).
* **Import Batch History (`gis_import_batches`):**
  1. `5eccf37d-971c-4a6e-8f93-c485d650d33c`: `geofabrik_osm`, `india_latest:boundaries`, `completed`, inserted `7,718` regions (`2026-12-08 23:26:21` -> `23:28:00`).
  2. `5538b030-e5e0-42ed-a85e-bfee57186962`: `PMC Final Prabhag Rachna 2022 / DataMeet (answerquest/pune-2022-)`, `region:pune-pmc`, `completed`, `53,574` objects -> inserted `132,307` segments (`2026-12-08 23:28:04` -> `23:42:13`).

---

## 5. Parent Corridor Backfill Status (`VERIFIED`)

* **Live State:** **Neither `--dry-run` nor `--apply` mutation has altered `srams_db`.**
* Read-only preflight call `inspect_corridor_backfill_plan(db)` executed during audit returned:
  ```json
  {
    "schema_ready": false,
    "has_road_corridors_table": false,
    "has_road_id_column": false,
    "active_segments_total": 132307,
    "segments_missing_road_id": 132307,
    "existing_corridors": 0
  }
  ```
* `road_segments` are currently **NOT** linked to parent `road_corridors`. After applying approved `015_road_corridors.sql`, run `python -m app.gis.cli backfill-corridors --dry-run` followed by `--apply` (`backend/app/gis/corridor_backfill.py`), which groups segments deterministically by `primary_osm_way_id` without modifying existing segment UUIDs or geometries.

---

## 6. Basemap vs Authoritative SRAMS Road Layer & Pipeline Details

* **External OSM Basemap (`GISBaseLayer.jsx` / `tileProvider.ts`):** Visual background raster tiles (OSM Standard or MapTiler fallback when configured). Simply rendering roads visually on a Leaflet map does **not** indicate SRAMS road records exist.
* **Authoritative SRAMS Vector & Feature Layers:** `VectorRoadLayer.jsx` / `/api/v1/gis/tiles/{z}/{x}/{y}.mvt` (`mvt_service.py`), `RoadSegmentLayer.jsx` / `/api/v1/road-segments?bbox=...`, `ActiveCoverageLayer.jsx` / `/api/v1/gis/coverage`. Unactivated regions return empty active coverage (`viewport_in_coverage: false`) so non-onboarded cities never falsely display SRAMS intelligence.
* **Spatial Math & CRS (`geometry_utils.py`, `segmentation.py`, `mvt_service.py`):**
  * Segmentation splits OSM ways at shared topological junctions only (avoiding false grade-separated overpass splits), projects lines to local UTM metric CRS via `pyproj`, breaks stretches >`100 m` uniformly (`MAX = 99.993 m` observed in Pune DB), and stores WGS84 SRID `4326` WKT.
  * Distance calculations (`haversine_distance_m`, `point_to_line_distance_m` in `geometry_utils.py`) use metric projections / geodesic meters, never raw degree differences.
  * MVT tiles tier road classes by zoom (`<=6` motorway/trunk/primary; `7–11` +secondary/tertiary; `>=12` all motorable) and simplify geometry for fast response (`14.1 ms` warm observed).
* **Known Unfinished GIS Item:**
  * `backend/app/services/road_lookup_service.py`: `_lookup_internal_gis()` line `97` executes `select(RoadSegment, RoadWayMetadata)` without `road_segment_load_options(session)` — will raise MySQL `Unknown column 'road_segments.road_id'` until `015` runs (or until `options(*road_segment_load_options(session))` is added).
