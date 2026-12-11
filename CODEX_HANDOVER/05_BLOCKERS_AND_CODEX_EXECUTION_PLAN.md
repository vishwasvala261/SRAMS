# 05 — Blockers, Future Execution Plan & Inspection Location Picker Spec

---

## 1. Prioritized Known Blockers & Gaps

| Priority | Category | Blocker / Gap | Evidence & Root Cause | Relevant Files | Requires DB Write / Migration? | Recommended Resolution |
|---|---|---|---|---|---|---|
| **P0 (Critical)** | Database | Missing `15` additive tables (`002`–`007`, `014`, `015`) & columns (`008`, `015`) on live `srams_db` | `inspect_pending_migrations` confirmed only `17` tables exist (`001`, `009`, `011`, `012` present; sessions, engineers, inspections, assignments, notifications, staging, corridors missing). | `backend/migrations/002..015.sql`, `backend/init_db.py` | **Yes (Pre-approved SQL boundary)** | Backup `srams_db` -> convert empty auth tables -> execute approved `002`–`008`, `014`, `015` cleanly. |
| **P0 (Critical)** | Database Collation | `departments`, `department_id_counters`, `administrators`, `civil_engineers` (`0` rows) are `utf8mb4_0900_ai_ci` vs `utf8mb4_unicode_ci` in `002`–`007` & `srams_db` | `INFORMATION_SCHEMA.COLUMNS` confirms mismatch; applying `002`–`007` directly triggers MySQL `ERROR 3780`. | `srams_db`, `backend/migrations/001..007.sql` | **Yes (Pre-approved on those 4 empty tables)** | Run `ALTER TABLE <tbl> CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci` on those 4 empty tables before `002`–`007`. |
| **P1 (High)** | GIS / Corridors | `road_corridors` table absent and `0 / 132,307` segments linked (`road_id`) | `015_road_corridors.sql` not applied; `/api/v1/roads` fails until `015` runs and backfill links segments. | `backend/migrations/015_road_corridors.sql`, `backend/app/gis/corridor_backfill.py` | **Yes (Pre-approved `015` + backfill)** | After `015`, run `python -m app.gis.cli backfill-corridors --dry-run` then `--apply`. |
| **P1 (High)** | Backend / Pre-015 Bug | `RoadLookupService._lookup_internal_gis` queries `RoadSegment` without `road_segment_load_options(session)` | `road_lookup_service.py:97` throws `Unknown column 'road_segments.road_id'` if called prior to `015` (`GIS` routes already have guard; lookup doesn't). | `backend/app/services/road_lookup_service.py` | **No** | Add `.options(*road_segment_load_options(session))` (plus `015` makes `road_id` exist too). |
| **P2 (High)** | Portal Feature Missing | **Inspection Location Picker (`NOT STARTED`)** | Admin schedule (`AdminScheduleInspection.jsx`) & Engineer wizard (`NewInspection.jsx`) accept manual text `road_id`/`location` only; `006`/`007` lack coordinate & `segment_id` fields. | See Section 3 below | **Yes — Separate Future DB Approval Needed** | Build shared React map picker + add nullable coordinate/segment columns via new `016_*` migration **after separate approval**. |
| **P2 (Medium)** | AI / Windows Runtime | ONNX export blocked by Windows App Control (`_ml_dtypes_ext.pyd`) | `torch.onnx.export` raises `ImportError` importing `onnx` -> `ml_dtypes`. Runtime currently depends on `PyTorch` + `Ultralytics`. | `backend/app/gis/ai_damage_service.py`, `backend/ai_models/` | **No** | Keep `ultralytics` (`rdd2022_yolov8s.pt`) active; export `.onnx` on an unrestricted Linux/build host if CPU-only `onnxruntime` deployment is needed later. |
| **P2 (Medium)** | Android Build | `:android-app` `.apk` unbuilt locally | `verify-kotlin.ps1` reports `Android SDK: NOT_CONFIGURED` (`ANDROID_HOME` absent); compileSdk `35` required. | `srams-gis/android-app/` | **No** | Install Android SDK Platform 35 + build-tools (or open in Android Studio) and run `./gradlew :app:assembleDebug`. |
| **P3 (Medium)** | Testing / E2E | Zero live MySQL E2E runs (`portal` + `AI` + `RHI`) | All integration tests used SQLite (`conftest.py`); live `srams_db` has `0` users/reports/assessments. | `backend/tests/`, `srams_db` | **Yes (via approved migrations first)** | After applying approved DB steps, verify full Admin/Citizen/Engineer flow against `srams_db` and headless browser E2E. |
| **P3 (Low)** | Repo / Security | Active tree has no `.git`; `SRAMS_AUTO_SCHEMA_BOOTSTRAP` defaults to `"1"` | `backend/run.py:14` runs `ensure_mysql_database_and_tables()` automatically if env var unset; active folder was extracted from ZIP without `.git`. | `backend/run.py`, `SRAMS-main-final/` | **No** | Keep `SRAMS-main-orig-backup` untouched; consider initializing Git commit cleanly after reviewing diffs; keep `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` during read-only inspection. |

---

## 2. Database Authorization Boundary

* **Pre-Approved Only:**
  1. Full backup of `srams_db`.
  2. Collation conversion (`utf8mb4_unicode_ci`) ONLY for the `4` empty (`0`-row) tables: `departments`, `department_id_counters`, `administrators`, `civil_engineers`.
  3. Migrations `002_admin_sessions.sql` through `008_unique_municipal_body.sql`, `014_osm_ingestion_staging.sql`, and `015_road_corridors.sql` (verifying `010`/`013` idempotency safely).
  4. Parent corridor backfill (`backfill-corridors --dry-run` -> `--apply`).
* **Requires Separate Explicit User Approval First:**
  * Any new schema change (e.g., `016_inspection_location_fields.sql` adding `segment_id`, `latitude`, `longitude`, `match_distance_m`, `location_accuracy_m`, `location_source` to `inspection_assignments` and `inspections`).
  * Any pan-India `.pbf` bulk road ingestion beyond Pune.

---

## 3. Detailed Blueprint: Inspection Location Picker (Future Work)

### Current Baseline
* **Admin Scheduling:** `src/pages/admin/AdminScheduleInspection.jsx` (manual `roadId`, `roadName`, `location`, `assignedEngineerId`, `deadline`) -> `src/services/assignmentService.js` (`createAdminAssignment`, `lookupRoadById`) -> `backend/app/routes/assignment_routes.py` (`GET /api/admin/roads/lookup`, `POST /api/admin/inspections/assignments`) -> `backend/app/services/assignment_service.py` -> `InspectionAssignment` (`backend/app/models/assignment.py`).
* **Engineer Workflow:** `NewInspectionSelection.jsx` -> `NewInspection.jsx` (Section B manual/prefilled inputs `insp-road-id`, `insp-road-name`, `insp-road-location`) -> `backend/app/services/inspection_service.py` (`get_initiation_context`, `save_draft`, `submit_inspection`, `_sync_inspection_to_gis`).
* **Existing Reusable Spatial Helpers Already Present:**
  * `match_report_to_segment(session, dialect_name, latitude, longitude, max_match_distance_m=35.0)` in `backend/app/gis/assessment_service.py` (uses Shapely + UTM `point_to_line_distance_m` from `geometry_utils.py`).
  * `search_roads(...)` (`GET /api/v1/road-segments/search`) & `GET /api/v1/road-segments/<id>` (`gis_routes.py`).
  * Frontend Leaflet/MVT components in `srams-gis/react/{GISMap,MapSearch,VectorRoadLayer,RoadSegmentLayer}.jsx` (`MapSearch` already supports road/locality/ID search).

### Recommended Architecture & Integration Plan (Do Not Implement Until Authorized)
1. **Shared Location Picker Component (`src/components/inspections/InspectionLocationPickerModal.jsx` or `srams-gis/react/`):**
   * Embed `<GISMap>` + `<GISBaseLayer>` + `<VectorRoadLayer>` + `<RoadSegmentLayer>` + `<MapSearch>`.
   * Modes: **(a)** search locality / road name / SRAMS `segment_id` / `road_code` (`searchRoadSegments`), **(b)** click an existing vector/GeoJSON road segment, or **(c)** click map to drop a pin -> call a lightweight nearest-road snap API (reusing `match_report_to_segment` / new `GET /api/v1/road-segments/nearest?lat=...&lon=...&max_distance_m=50` scoped to authorized staff regions!).
   * Display card: `road_id` / `road_code`, `segment_id`, snapped `lat/lon`, `admin_region` hierarchy names, and `match_distance_m`; if no segment matches within tolerance, allow explicit `"Confirm Manual Pin Location"` override flagging `location_source = "manual_pin"`.
   * Expose explicit `Confirm` and `Cancel` buttons returning structured payload `{ road_id, segment_id, road_name, location, latitude, longitude, match_distance_m, admin_region_name, location_source }`.
2. **Backend Schema Extension (Needs New Migration `016_*` + Separate Approval):**
   * Add nullable fields to both `inspection_assignments` (`models/assignment.py`) and `inspections` (`models/inspection.py`): `segment_id VARCHAR(36) NULL`, `road_code VARCHAR(64) NULL`, `latitude DOUBLE NULL`, `longitude DOUBLE NULL`, `match_distance_m DOUBLE NULL`, `location_source VARCHAR(32) NULL`, `region_name VARCHAR(200) NULL`. Preserve backward compatibility for manual entries where coordinates are omitted.
3. **End-to-End Integration Points:**
   * **Admin Schedule:** Add `"Pick Location on Map"` button next to `Lookup Location` in `AdminScheduleInspection.jsx:308`, populating `form` + hidden location metadata sent in `createAdminAssignment`.
   * **Assigned Engineer Continuity:** `assignment_service.py` / `inspection_service.py` (`get_initiation_context`) forwards those coordinates + `segment_id` into `NewInspection.jsx` (`assignmentContext` banner + Section B read-only preview/mini-map pin!).
   * **Independent Engineer Inspection:** Add `"Pick Location on Map"` inside Section B of `NewInspection.jsx:901` (`!assignmentContext`), persisting `segment_id` directly so `_sync_inspection_to_gis()` avoids fuzzy name matching when exact `segment_id` was chosen!

---

## 4. Prioritized Future Execution Plan for Codex

1. **Step 1 — Verify Workspace & Diff Baseline:** Read `00`–`07`, check active directory (`SRAMS-main-final\SRAMS-main`), do **not** run destructive file operations. Fix `RoadLookupService._lookup_internal_gis` pre-015 `.options(*road_segment_load_options(session))` if testing pre-migration.
2. **Step 2 — Database Dump Backup:** Run `mysqldump` of `srams_db` to `<backup-directory>\srams_db_pre_mig.sql`.
3. **Step 3 — Execute Pre-Approved DB Alignment (Only Authorized Scope):**
   * Verify `departments`, `department_id_counters`, `administrators`, `civil_engineers` still have `0` rows -> `CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci`.
   * Verify `road_maintenance_actions` columns (`013`) and `admin_regions` (`010`).
   * Apply `002_admin_sessions.sql` through `008_unique_municipal_body.sql`, `014_osm_ingestion_staging.sql`, and `015_road_corridors.sql`.
4. **Step 4 — Verify Migrations & Execute Corridor Backfill:**
   * Run `inspect_pending_migrations()` -> verify empty missing list.
   * Run `python -m app.gis.cli backfill-corridors --dry-run`, inspect counts (`53,574` ways / `132,307` segments), then run `--apply`.
5. **Step 5 — Verify GIS & Parent-Road Integrity on Live MySQL:** Probe `/api/v1/roads`, `/api/v1/roads/<id>/segments`, `/api/v1/road-segments/<id>` (`road_id` + `road_code` present), MVT tiles, and bilingual Pune search.
6. **Step 6 — Propose & Request Approval for Picker Schema (`016`):** Prepare additive `016` DDL + `models/{assignment,inspection}.py` diff and ask user before altering `srams_db`.
7. **Step 7 — Implement Shared Inspection Location Picker:** Build `GET /api/v1/road-segments/nearest` + shared React picker component + integrate into `AdminScheduleInspection.jsx`, `NewInspection.jsx`, and `inspection_service._sync_inspection_to_gis`.
8. **Step 8 — Run Live MySQL E2E Verification & Demo Walkthrough:** Register PMC dept, provision engineer, upload real geotagged road damage image via `/api/v1/reports` (YOLOv8 -> `srams-rhi-v2`), schedule inspection via Admin picker, complete wizard as Engineer, verify Admin dashboard KPIs + RHI transition (`ai_estimated` -> `verified`).
9. **Step 9 — Android SDK / APK Build:** Install/configure Android SDK 35 (`ANDROID_HOME`) and run `./gradlew :app:assembleDebug` inside `srams-gis/android-app/` (and test against LAN/emulator `10.0.2.2:5000`).
10. **Step 10 — Re-Run Full Suites & Finalize Report:** Confirm JS (`29+`), Kotlin (`verify-kotlin.ps1`), Vite `npm run build`, and Python `pytest` (`172+`) plus live MySQL checks all green.
