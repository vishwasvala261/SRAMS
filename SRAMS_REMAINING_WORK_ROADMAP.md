# SRAMS — Remaining Work & Integration Roadmap

This roadmap strictly follows the required engineering sequence: stabilize core backend, database, and GIS integration first (Phase 1) before loading full regional/national road data (Phase 2), stabilizing the Android citizen client (Phase 3), building YOLOv8 AI & formal RHI scoring (Phase 4), and running final E2E/security sign-off (Phase 5).

---

## Phase 1 — Backend Merge Recovery, Database Repair & Core GIS Stabilization
**Goal:** Restore a single coherent, buildable Flask + MySQL + React baseline where existing portal & GIS routes run cleanly without crashes.
**Estimated Effort:** 3–4 engineering days.

### Tasks & Code Targets
1. **Restore Missing `Config` Attributes (`backend/app/config.py`):**
   * Re-add `max_image_upload_bytes`, `gis_tile_cache_seconds`, `gis_privacy_storage_dir`, `gis_gps_max_accuracy_m`, `gis_gps_match_max_distance_m`, `gis_duplicate_radius_m`, `gis_data_dir`, `gis_pbf_path`, `gis_pbf_url`, `gis_max_segment_length_m`, `gis_mysql_data_directory`, `migration_database_url`, `rate_limit_enabled`, `allow_public_department_registration`, and `registration_bootstrap_token`.
   * Reconcile `.env` resolution policy cleanly with `backend/tests/test_config_env.py` (eliminate machine-specific `D:\...` test expectations in favor of portable config tests).
2. **Fix App Factory & Auth/CORS Wiring (`backend/app/__init__.py`, `department_routes.py`, `gis_routes.py`):**
   * Expose/standardize extension key `"auth"` alongside `"auth_service"`, or update `gis_routes.py:1947` to read `"auth_service"`.
   * Fix `department_routes.py:85` (`"db"` -> `"database"`).
   * Wire `@app.before_request` to invoke `RateLimiter`.
   * Add `Authorization` to `Access-Control-Allow-Headers` (`app/__init__.py:132-134`).
   * Wrap optional principal lookup in `gis_routes.py:322,1455,1564` inside `try ... except AuthError` so expired tokens never trigger HTTP 500.
   * Deduplicate `/api/admin/engineers` blueprints (`engineer_routes.py` vs `admin_engineer_routes.py`).
3. **Unify Portal & GIS Auth + Staff Models:**
   * Decide and implement one authoritative engineer entity (migrate GIS references off duplicate `civil_engineers` onto `engineers`, or synchronize both tables cleanly during admin provisioning) and either expose `/api/departments/login|me|logout` & `/api/engineers/login|me|logout` for Bearer clients (Android + `srams-gis`) OR migrate `srams-gis` & `NationalGISPage.jsx` to seamlessly support cookie sessions + Bearer tokens.
4. **Repair SQL Migrations (`backend/migrations/` & `backend/app/gis/`):**
   * Change `COLLATE=utf8mb4_0900_ai_ci` -> `COLLATE=utf8mb4_unicode_ci` in `012_roles_inspections_and_tokens.sql` and `015_road_corridors.sql`.
   * Guard non-idempotent `ALTER TABLE` statements in `007`, `008`, and `013` via `information_schema` checks; make schema usage (`USE` vs active connection DB) consistent across `001`–`015`.
   * Update stale filenames in `migrate.py` (`009_`, `010_`), `roles_migration.py` (`012_`), and `maintenance_migration.py` (`013_`); unify CLI entrypoints (`app.gis.cli` vs `gis.cli`).
5. **Fix Web Frontend & Admin Dashboard Wiring (`src/`):**
   * Reconcile `NationalGISPage.jsx` authentication with `/admin/login` and `/engineer/login` cookie sessions.
   * Update `DashboardMapWorkspace.jsx` so Leaflet basemap + corridor view still renders cleanly when a department lacks mapped GIS regions, and wire `AdminDashboard.jsx` to real API data (`listAdminNotifications`, `/api/v1/gis/summary`, `/api/v1/roads`, `RepairPriorityPanel`, `RoadSummaryCards`, `activeCoverageRegions`, `reports`, `assignedEngineers`).
   * Address dead sidebar items (`NavigationMenu.jsx`) and Engineer placeholder routes (`EngineerModulePlaceholder.jsx`) or scope out clearly for Phase 5.

### Phase 1 Acceptance Criteria
* Clean MySQL 8.0 migration (`001` through `015`) executes zero errors with `SRID 4326` spatial indexes verified.
* `npm install` + `npm run build` succeed cleanly (`dist/` built).
* All existing Python backend suites (`pytest`, `123` tests) and Node suites (`29` tests) pass without mocked `Config` overrides.
* Admin can log in, open `/admin/dashboard` & `/gis`, search roads, view vector tiles, assign an engineer, and see dashboard KPIs & notifications load without 404/500 errors.

---

## Phase 2 — Real Road Geometry Coverage (Pune Pilot First, Then Pan-India)
**Goal:** Populate `admin_regions`, `road_corridors`, `road_segments`, and `road_way_metadata` in MySQL 8.0 with verified geometries (Pune operational first, Maharashtra/India scalable).
**Estimated Effort:** 2–3 engineering days (excluding bulk PBF download time).
**Dependencies:** Phase 1 complete, running MySQL 8.0 with adequate disk tablespace, Pune/Maharashtra `.osm.pbf` extract (e.g., Geofabrik).

### Tasks
1. **Load National & Pune Admin Boundaries:** Populate India -> Maharashtra -> Pune District -> Pune Municipal Corporation (PMC) & Pimpri-Chinchwad (`admin_regions`), verify LGD code `251530` alignment with PMC department registration, and mark PMC `activation_status = 'active'`.
2. **Run Pune Road Geometry Ingestion:** Ingest PMC road network into `road_segments` and `road_corridors` (`SRID 4326`) using `app.gis.importer` or `osm_ingestion` CLI, validate geometries against `backend/app/gis/data/pilot/southern_pune_road_candidates.csv`, and rebuild MVT/search metadata (`metadata_backfill.py`).
3. **Establish Pan-India Tiered Scaling:** Validate national overview queries (`national_overview.py`), zoom-tiered MVT filtering (`z0–z16`), corridor batch loading, and staged `osm_ingestion` cell promotion for additional states/cities without blocking dashboard queries.

### Phase 2 Acceptance Criteria
* `SELECT COUNT(*) FROM road_segments WHERE municipality_region_id = ...` confirms full PMC road geometry coverage (>0 roads, valid `LINESTRING`/`MULTILINESTRING` SRID 4326).
* `/admin/dashboard` displays actual SRAMS Pune corridors over the basemap and MVT tiles render crisp green/yellow/red/grey vector geometry independently of OSM basemap labels.
* Unactivated regions display `"Region mapped cleanly; awaiting SRAMS activation"` rather than misleadingly claiming all roads are `"good"`.

---

## Phase 3 — Citizen Android Application Integration & Verification
**Goal:** Compile a clean Android APK and validate end-to-end geotagged damage reporting against the live backend.
**Estimated Effort:** 2–3 engineering days.
**Dependencies:** Phases 1 & 2, Android SDK (API 35) + Gradle wrapper installed.

### Tasks
1. Add checked-in Gradle wrapper (`gradlew` / `gradlew.bat`) to `srams-gis/android-app` and `srams-gis/kotlin`; run `./gradlew test` and `./gradlew :app:assembleDebug` locally.
2. Upgrade `CitizenReportActivity.kt` camera capture from low-resolution `TakePicturePreview` thumbnail bitmap to full-resolution `TakePicture` (`FileProvider`) JPEG capture preserving clear road surface detail.
3. Add local persistence (`DataStore` or `Room`) for submitted `report_id`s and build a "My Submitted Reports" status tracker querying `GET /api/v1/reports/<report_id>` (`privacy_status`, `matching_status`, linked segment/road status).
4. Configure network base URL (`SRAMS_API_BASE_URL`) for device/emulator testing against live Flask backend; verify multipart upload, EXIF stripping, Haar redaction, GPS snapping (`<= 35m`), and dashboard report visibility.

### Phase 3 Acceptance Criteria
* Reproducible `app-debug.apk` build succeeds cleanly with `./gradlew assembleDebug` and `SramsGisSdkTest` passes cleanly.
* Physical device or emulator captures photo + GPS + accuracy (`location_accuracy_m`) + UTC timestamp, uploads to `/api/v1/reports`, matches active Pune road segment, strips EXIF/redacts faces & plates, and persists/displays report status in the app and web admin portal.

---

## Phase 4 — YOLOv8 AI Damage Detection & Road Health Index (RHI)
**Goal:** Replace placeholder/manual tags with real trained YOLOv8 inference and implement a multi-factor Road Health Index that integrates AI predictions, engineer inspections, road metadata, and maintenance history.
**Estimated Effort:** 5–8 engineering days (model sourcing/training + pipeline integration).
**Dependencies:** Phases 1–3 operational; labeled pothole/crack dataset (e.g., RDD2022 India subset + Pune samples).

### Tasks
1. **YOLOv8 Dataset, Training & Evaluation Pipeline:**
   * Create `backend/ai/` (or `ai_pipeline/`) housing reproducible dataset manifest, preprocessing, training script (classes: `pothole`, `crack`, `rutting`, `waterlogging`), and validation report (mAP@0.5, precision, recall, confusion matrix saved from real runs).
   * Store versioned model weights cleanly outside git bloat (`.pt` / `.onnx`) with configurable `YOLO_MODEL_PATH`.
2. **Backend Inference Service:**
   * Run YOLOv8 inference on redacted/privacy-cleared citizen report images and optionally assist engineer inspection photos; persist bounding boxes, class labels, calibrated confidence, and real `model_version` into `ai_detection_results`.
   * Enforce separation: AI output (`ai_detection_results`) remains advisory/unverified until reviewed or superseded by municipal engineer inspections (`inspections` / `road_maintenance_actions`).
3. **Formal Road Health Index & Priority Engine:**
   * Replace `"srams-rhi-v1"` citizen-only score with a documented composite formula combining: verified engineer defect severity (`inspections` & `road_maintenance_actions`), AI detection severity & confidence, citizen complaint density, road class/importance, road age / time since last maintenance, and surface decay.
   * Populate `inspections.calculated_priority` and synchronize `road_assessments` (`road_segments.condition` + `maintenance_priority`) cleanly.
4. **Inspection Photo Privacy Hardening:** Route portal inspection photo uploads (`inspection_routes.py`) through EXIF stripping & redaction (`privacy_service.py`) prior to public/admin preview.

### Phase 4 Acceptance Criteria
* Real `yolov8` inference runs end-to-end on uploaded pothole/crack images and writes bounded confidence scores (`> 0.0`) with distinguishable `AI Predicted` vs `Engineer Verified` UI badges.
* Submitting an Android/Web citizen photo automatically creates real AI detection rows, triggers updated RHI score calculation, and updates the Admin Repair Priority table dynamically.

---

## Phase 5 — End-to-End Verification, Security Hardening & Demonstration Readiness
**Goal:** Complete full-stack verification, fix remaining dead navigation modules, confirm security posture, and prepare final reproducible demo scripts.
**Estimated Effort:** 2–3 engineering days.

### Tasks
1. Wire or explicitly scope out remaining Admin sidebar routes (`road-management`, `maintenance`, `complaints`, `reports-analytics`) and Engineer placeholder routes (`/engineer/assessment`, `/reports`, `/complaints`, `/maintenance`) so no live UI links are dead or misleading.
2. Execute security verification: test active rate limiting, CSRF enforcement, token revocation on logout, strict jurisdiction isolation across two seeded municipalities (e.g., PMC vs SMC), upload validation, and zero hardcoded secrets.
3. Run full test matrix cleanly (`pytest` backend suite, `npm run build` + frontend tests, Kotlin/Android tests) against real MySQL 8.0 (`TEST_DATABASE_URL`), measure MVT & spatial search latency on Pune dataset, and document exact start/demo runbook.

### Phase 5 Acceptance Criteria
* Zero broken routes or placeholder pages reachable in demo flows.
* Complete end-to-end scenario passes uninterrupted: Admin login -> Pune Corridor Dashboard -> Citizen Android photo upload -> YOLOv8 detection & PII blur -> Updated RHI Priority Rank -> Engineer field assignment & mobile/web inspection -> Admin verification & road condition transition (`red` -> `green`).
