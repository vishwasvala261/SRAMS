# SRAMS — GIS & Database Audit

**Scope:** MySQL 8.0 Schema, SQL Migrations (`001`–`015`), Spatial Indexing & SRID 4326 Handling, Vector Tile Pipeline, Pune Coverage, and Pan-India Ingestion Pipeline.

---

## 1. GIS Architecture Overview

SRAMS intentionally separates **background cartographic basemaps** from **SRAMS internal road assets and condition telemetry**:

1. **Basemaps (External Visual Context):** Leaflet / React-Leaflet (`srams-gis/react/GISBaseLayer.jsx`) and MapLibre Android (`srams-gis/kotlin/.../SramsTileProviderManager.kt`) render MapTiler vector/raster styles when configured or OpenStreetMap (`tile.openstreetmap.org`) tiles with bounded runtime error fallback (`srams-gis/core/tileProvider.ts`).
2. **SRAMS Road & Boundary Layer (Authoritative Asset Store):**
   * **Database:** MySQL 8.0 spatial columns (`GEOMETRY SRID 4326`, long-lat axis order) managed via custom dialect adapter `backend/app/models/gis_types.py` (`ST_GeomFromText(..., 4326, 'axis-order=long-lat')` and `MBRIntersects` on MySQL, with bounding-box fallback on SQLite in tests).
   * **Wire Transport:**
     * Zoom-tiered Mapbox Vector Tiles (`/api/v1/gis/tiles/{z}/{x}/{y}.mvt`, `backend/app/gis/mvt_service.py`) generated server-side via `mapbox-vector-tile` (`RoadSegment` + `AdminRegion` layers).
     * Bounded GeoJSON REST queries (`/api/v1/road-segments?bbox=...`, `/api/v1/roads`, `/api/v1/road-segments/search`, `/api/v1/road-segments/batch`).
   * **Frontend GIS Packaging:** Canonical schemas (`srams-gis/contracts/`), framework-agnostic TypeScript client (`srams-gis/core/`), and modular React components (`srams-gis/react/`), re-exported through thin shims in `src/components/gis/`.
3. **Current Dashboard Disconnect:** `AdminDashboard.jsx` renders `<GISMap>` directly inside `DashboardMapWorkspace.jsx` rather than mounting `<SramsGisWorkspace>`. If `/api/v1/gis/principal` returns `gis_configured: false` or an error, `DashboardMapWorkspace.jsx` renders `"GIS coverage is not yet configured for your department."` with no map canvas.

---

## 2. Database Schema Inventory

### 2.1 Core Municipal Portal Tables (`001`–`008`)

| Migration | Tables / Columns Created or Altered | Charset / Collation | Role |
|---|---|---|---|
| `001_initial_schema.sql` | `department_id_counters`, `departments`, `administrators` | `utf8mb4_unicode_ci` | Municipal departments, LGD/body identifiers, admin accounts |
| `002_admin_sessions.sql` | `admin_sessions` | `utf8mb4_unicode_ci` | Cookie-backed admin sessions & CSRF tokens |
| `003_engineers.sql` | `engineers` | `utf8mb4_unicode_ci` | Portal civil engineers (FK to `departments` & `administrators`) |
| `004_engineer_registration_hardening.sql` | `engineers.other_qualification`, `engineer_sequence_counters` | `utf8mb4_unicode_ci` | Qualification column & sequence counters |
| `005_engineer_sessions.sql` | `engineer_sessions` | `utf8mb4_unicode_ci` | Cookie-backed engineer sessions & CSRF tokens |
| `006_inspections.sql` | `inspection_id_counters`, `inspections`, `inspection_damage_types`, `inspection_safety_hazards`, `inspection_photographs` | `utf8mb4_unicode_ci` | Field inspection forms & photos (disconnected from `road_segments` FK) |
| `007_inspection_assignments.sql` | `assignment_id_counters`, `inspection_assignments`, `notifications`, `assignment_activity_history`, `inspections.assignment_id` FK | `utf8mb4_unicode_ci` | Admin-to-engineer assignment scheduling & notifications |
| `008_unique_municipal_body.sql` | Unique index/constraint changes on `departments` | — | Enforces unique municipal governing body registrations |

### 2.2 GIS, Privacy, Corridors & Ingestion Tables (`009`–`015`)

| Migration | Tables / Columns Created or Altered | Geometry / SRID / Spatial Indexes | Charset / Collation |
|---|---|---|---|
| `009_national_gis_schema.sql` | `gis_import_batches`, `admin_regions`, `road_segments`, `road_segment_sources`, `road_segment_relationships`, `gis_source_mappings`, `road_assessments`, `citizen_reports`, `ai_detection_results`, `image_privacy_records` | `admin_regions.geometry` & `road_segments.geometry`: `GEOMETRY SRID 4326 NOT NULL` with `SPATIAL KEY sx_admin_regions_geometry` & `SPATIAL KEY sx_road_segments_geometry` | `utf8mb4_unicode_ci` |
| `010_regional_activation.sql` | `admin_regions.activation_status`, `activated_at`; conditional `road_segments.municipality_region_id` FK | — | — |
| `011_road_search_metadata.sql` | `road_way_metadata` | — | `utf8mb4_unicode_ci` |
| `012_roles_inspections_and_tokens.sql` | `revoked_auth_tokens`, `civil_engineers`, `road_maintenance_actions` | — | `revoked_auth_tokens` & `road_maintenance_actions`: `utf8mb4_unicode_ci`; **`civil_engineers`: `utf8mb4_0900_ai_ci` (COLLISION)** |
| `013_maintenance_evidence_and_assignments.sql` | `ALTER TABLE road_maintenance_actions` (adds evidence & assignment columns) | — | — |
| `014_osm_ingestion_staging.sql` | `osm_ingestion_batches`, `osm_ingestion_cells`, `osm_staged_ways` | — | Default DB collation (no `USE srams_db;`) |
| `015_road_corridors.sql` | `road_corridors`, `road_segments.road_id` FK (`fk_road_segments_road_corridor`) | `road_corridors.geometry`: `GEOMETRY NULL SRID 4326` (no spatial index; nullable) | **`utf8mb4_0900_ai_ci` (COLLISION)** on `road_corridors` & `road_segments.road_id` |

---

## 3. Critical Migration & Schema Findings

1. **Duplicate / Broken Foreign Key Collations (`ERROR 3780` on MySQL 8.0):**
   * `012_roles_inspections_and_tokens.sql` line 36 declares `civil_engineers` as `COLLATE=utf8mb4_0900_ai_ci`, while its FK references `departments.department_id` (`001_initial_schema.sql`, `COLLATE=utf8mb4_unicode_ci`).
   * `015_road_corridors.sql` line 46 declares `road_corridors` as `COLLATE=utf8mb4_0900_ai_ci`, while six FKs (`region_id`, `country_region_id`, `state_region_id`, `district_region_id`, `subdistrict_region_id`, `municipality_region_id`) reference `admin_regions.region_id` (`009_national_gis_schema.sql`, `COLLATE=utf8mb4_unicode_ci`), and line 58 adds `road_segments.road_id` with `COLLATE utf8mb4_0900_ai_ci`.
   * On a clean MySQL 8.0 database, `012` and `015` fail with foreign-key string collation incompatibility (`ERROR 3780`).
2. **Broken Python Migration Runners (`backend/app/gis/`):**
   * `backend/app/gis/migrate.py:69-70` hardcodes obsolete filenames `002_national_gis_schema.sql` and `003_regional_activation.sql` (files are numbered `009_` and `010_`).
   * `backend/app/gis/roles_migration.py:21` hardcodes `005_roles_inspections_and_tokens.sql` (file is `012_`).
   * `backend/app/gis/maintenance_migration.py:21` hardcodes `006_maintenance_evidence_and_assignments.sql` (file is `013_`).
   * `backend/init_db.py` executes SQLAlchemy `db.create_all()` plus hardcoded incremental `ALTER` helpers mirroring `004`, leaving SQL migration files `005`–`015` unexecuted when initializing via `init_db.py`.
3. **Non-Idempotent SQL Scripts:**
   * `007_inspection_assignments.sql` (`line 103`), `008_unique_municipal_body.sql` (`lines 6, 13`), and `013_maintenance_evidence_and_assignments.sql` (`line 7`) run bare `ALTER TABLE` without `information_schema` existence checks, failing if executed twice.
   * `001`–`013` hardcode `USE srams_db;`, whereas `014`–`015` omit `USE`, causing schema mismatch if executed from a session without a selected default database or targeting an alternate schema name.
4. **Dual Split Schema Entities:**
   * `inspections` (`006`) tracks free-text `road_id`, `road_name`, and `location` without a foreign key to `road_segments.segment_id` or `road_corridors.road_id` (`road_lookup_service.py` attempts lookup only during admin assignment creation).
   * GIS field actions write to `road_maintenance_actions` (`012`/`013`) and use `civil_engineers` (`012`), completely isolated from portal `engineers` (`003`) and `inspections` (`006`).
   * `road_assessments` (`009`) evaluates only `citizen_reports` + `ai_detection_results`, never consuming `inspections` (`006`).
5. **Dual GIS CLI Packages:** Both `backend/app/gis/cli.py` (497 lines) and `backend/gis/cli.py` exist alongside `backend/app/gis/osm_ingestion/cli.py` (200 lines), creating entrypoint ambiguity.

---

## 4. Live Database Connectivity & Coverage Reality

### 4.1 Read-Only Host Database Check

* **MySQL Client:** Installed at `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe` (`Ver 8.0.46 for Win64`).
* **MySQL Service Status:** TCP port `127.0.0.1:3306` is **not listening** (`False`).
* **Environment Configuration:** `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DATABASE_URL`, and `SECRET_KEY` are all `UNSET`. No `backend/.env` file exists in the repository.
* **Result:** Live read-only schema/row count inspection could not execute. Within this deliverable, **0 road segments, 0 admin regions, and 0 inspections are loaded in a running database**.

### 4.2 Pune Coverage Status

* **Existing Assets on Disk (`backend/app/gis/data/`):**
  * `pune_pmc_boundary.geojson` (32,830 bytes)
  * `pilot/southern_pune_road_candidates.csv` (27,920 bytes, 50 named road candidates listed)
  * `pilot/southern_pune_road_candidates.geojson` (1,760,484 bytes)
  * `pilot/southern_pune_road_validation.json` (132,791 bytes)
  * `pilot/southern_pune_road_report.md` (10,853 bytes), `southern_pune_road_preview.html`, `southern_pune_map_preview.png`
* **Operational Verdict:** **Not operational.** Pune geometries exist only as static pilot JSON/GeoJSON/CSV files generated during earlier testing (with 36 of 50 candidates reported matched in `southern_pune_road_report.md`). None are imported into `srams_db`, and PMC region activation (`admin_regions.activation_status = 'active'`) has not run locally.

### 4.3 Pan-India Coverage Status & Road Ingestion Pipeline

* **Pipeline Implemented (`backend/app/gis/` & `osm_ingestion/`):**
  * Offline PBF ingestion pipeline (`importer.py`, `pbf_reader.py`, `boundaries.py`, `segmentation.py`, `national_overview.py`, `cli.py`) streams `.osm.pbf` extracts into `admin_regions`, `road_segments`, and `road_corridors`.
  * Resumable staged OSM grid ingestion (`osm_ingestion/` — `grid.py`, `provider.py`, `extractor.py`, `staging.py`, `normalizer.py`, `deduplicator.py`, `promoter.py`, `audit.py`, `checkpoints.py`, `cli.py`) splits regions into grid cells, queries OSM providers (Overpass / Ohsome), stages `osm_staged_ways`, and promotes normalized corridors/segments.
* **Blockers Preventing Ingestion Today:**
  1. Missing `.osm.pbf` dataset (`india-latest.osm.pbf` not present in workspace) and unset `OHSOME_API_KEY` / MySQL server stopped.
  2. `backend/app/config.py` dropped `gis_data_dir`, `gis_pbf_path`, `gis_pbf_url`, `gis_max_segment_length_m`, `gis_mysql_data_directory`, and `migration_database_url` required by CLI ingestion commands.
  3. Migrations `012` and `015` fail FK collation validation on clean MySQL 8.0 initialization.
* **Operational Verdict:** **Planned & scripted in Python, zero nationwide or regional data ingested in this repository environment.**
