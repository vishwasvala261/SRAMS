# SRAMS — Feature Completion Matrix

**Status Classification Scale (Section 5 Standard):**
1. **Not present**
2. **Present as a placeholder**
3. **Partially implemented**
4. **Implemented but not integrated**
5. **Integrated but failing**
6. **Unit-tested**
7. **Integration-tested**
8. **Verified against the configured live database**
9. **Demonstrated end-to-end**

---

## 1. Administration & Engineer Web Portal

| Feature | Status | Code Evidence | Missing Work | Dependencies |
|---|---|---|---|---|
| **Department Registration & LGD Lookup** | **3. Partially implemented** (Blocked live DB) | `backend/app/routes/department_routes.py` (`/register`, `/check-municipal-body`), `src/pages/admin/DepartmentRegistration.jsx`, `location_routes.py` | Fix `KeyError: 'db'` on `GET /api/departments` (`department_routes.py:85`); restore registration policy flags in `Config`; run against live MySQL | MySQL 8.0 (`departments`, `administrators`, counters), external/fallback LGD directory |
| **Admin Cookie Auth & CSRF Portal** | **4. Implemented but not integrated with GIS UI** | `backend/app/routes/auth_routes.py` (`/api/auth/login|me|logout`, `/api/admin/portal`), `src/context/AuthContext.jsx`, `AdminLogin.jsx` | Share session state with `/gis` (`NationalGISPage.jsx`) or support cookie fallback cleanly; build frontend & run against DB | `admin_sessions`, `administrators`, Flask `SECRET_KEY` |
| **Admin Bearer Auth (`/api/departments/login|me|logout`)** | **1. Not present** (Regression from handoff) | Present in `srams-gis/core/authClient.ts` and `SramsGisClient.kt`, tested in `test_security_and_workflows.py`, **omitted** from `backend/app/routes/department_routes.py` | Port `/login`, `/me`, `/logout` to `department_routes.py`; fix `extensions["srams"]["auth"]` key in `app/__init__.py`; add `Authorization` to CORS | `AuthService`, `revoked_auth_tokens` (`012`), `Config.auth_secret_key` |
| **Portal Engineer Management & Cookie Auth** | **3. Partially implemented** | `engineer_routes.py` + `admin_engineer_routes.py` (duplicate `/api/admin/engineers`), `engineer_auth_routes.py`, `EngineerManagement.jsx`, `EngineerLogin.jsx` | Deduplicate `/api/admin/engineers` blueprints; unify `engineers` (`003`) with GIS `civil_engineers` (`012`) | `engineers`, `engineer_sessions`, `departments` |
| **GIS Civil Engineer Bearer Auth (`/api/engineers/login`)** | **1. Not present** (Model/service disconnected) | `app/models/auth_roles.py` (`CivilEngineer`), `srams-gis/core/authClient.ts`, `SramsGisClient.kt`; **no route** exists in `backend/app/routes/` | Restore `/api/engineers/login|me|logout` & `/api/departments/engineers` OR migrate GIS auth onto unified `engineers` + `engineer_auth_service.py` | Unified engineer table, `revoked_auth_tokens` (`012`) |
| **Admin Dashboard — Overview & Priority KPIs** | **2. Present as a placeholder** | `AdminDashboard.jsx:383,624,627` passes `notifications={[]}`, `<RepairPriorityPanel records={[]} />`, `<RoadSummaryCards />` (no counts) | Wire `RepairPriorityPanel` and `RoadSummaryCards` to `/api/v1/gis/summary` & `/api/v1/roads` / assessments; wire `listAdminNotifications` | Operational GIS DB, populated `road_assessments` |
| **Admin Dashboard — Road Condition GIS Map** | **5. Integrated but failing** | `AdminDashboard.jsx:393-623` -> `DashboardMapWorkspace.jsx` -> `<GISMap>` (gates map on `gisContext?.gis_configured`); search + detail drawer + inspection panel | Always render base map even if jurisdiction unmapped; pass `activeCoverageRegions`, `reports`, `assignedEngineers`, legend/filters or embed `<SramsGisWorkspace>`; fix backend `Config`/`auth` crashes | Fixed `Config`, fixed `KeyError: 'auth'`, seeded `admin_regions` + `road_segments` |
| **Admin Sidebar Modules (Road Mgmt, Maintenance, Complaints, Reports)** | **2. Present as a placeholder** | `src/components/admin/dashboard/NavigationMenu.jsx:18-48` omits `path`; `AdminDashboard.jsx:340` ignores clicks without `path` | Implement dedicated views/routes or deep-link panels for Road Management, Maintenance Queue, Citizen Complaints, and Reports/Analytics | Populated maintenance, reports, and road records |
| **Portal Inspection Assignments & Field Inspections** | **4. Implemented but not integrated with GIS** | `assignment_routes.py`, `inspection_routes.py`, `AdminScheduleInspection.jsx`, `MyScheduledInspections.jsx`, `NewInspection.jsx`, `InspectionPhotoUploader.jsx` | Sync portal inspections (`inspections`) with GIS `road_segments`/`road_assessments`/`road_maintenance_actions`; add photo privacy redaction | `inspection_assignments`, `inspections`, `road_lookup_service.py` |
| **Engineer Sidebar Modules (Assessment, Reports, Complaints, Maintenance)** | **2. Present as a placeholder** | `src/App.jsx:168-198` maps `/engineer/assessment`, `/reports`, `/complaints`, `/maintenance` to `EngineerModulePlaceholder.jsx` | Replace placeholders with real engineering GIS assessment, complaint review, and maintenance execution UIs | Unified engineer portal + GIS APIs |

---

## 2. GIS & Pan-India Road Asset Management

| Feature | Status | Code Evidence | Missing Work | Dependencies |
|---|---|---|---|---|
| **Spatial Database Schema (`SRID 4326`, Indexes)** | **3. Partially implemented** (SQL has FK collation errors) | `009_national_gis_schema.sql` (`SPATIAL KEY`), `010`, `011`, `014`, `015`; `backend/app/models/gis.py`, `gis_types.py` | Fix `utf8mb4_0900_ai_ci` -> `utf8mb4_unicode_ci` in `012` & `015`; fix `migrate.py`/`roles_migration.py`/`maintenance_migration.py` filenames; execute on MySQL 8.0 | Running MySQL 8.0 server, `.env` credentials |
| **National Region Hierarchy (`/api/v1/regions*`, Overview)** | **5. Integrated but failing** (DB empty; `Config`/env absent locally) | `gis_routes.py:181-269,1427`, `national_overview.py`, `boundaries.py`, `regions.py` | Provision MySQL, load LGD + OSM `admin_regions`, run verification against real DB | MySQL `admin_regions`, Census/OSM boundaries |
| **Tile Provider & MapTiler/OSM Fallback** | **6. Unit-tested** (Mocked JS; unverified live build) | `srams-gis/core/tileProvider.ts`, `srams-gis/react/GISBaseLayer.jsx`, `srams-gis/tests/core.test.mjs`, `src/__tests__/gisFrontend.test.mjs` | Verify live browser tile loading with optional MapTiler key & OSM fallback after `npm run build` | `npm install`, `VITE_MAPTILER_API_KEY` (optional) |
| **MVT Vector Tiles (`/api/v1/gis/tiles/{z}/{x}/{y}.mvt`)** | **5. Integrated but failing** | `gis_routes.py:1547-1594`, `mvt_service.py` (**crashes line 1590** on missing `cfg.gis_tile_cache_seconds`; line 1564 uncaught `AuthError`) | Restore `Config.gis_tile_cache_seconds`; wrap optional principal resolution; ingest real roads and verify MVT tile decoding against MySQL | Fixed `Config`, populated `road_segments`, `mapbox-vector-tile` |
| **Corridor & Segment Search + Spatial BBOX Filtering** | **5. Integrated but failing** | `gis_routes.py:270-1290`, `search_service.py`, `roadSearchUtils.js`, `tests/roadSearch.test.mjs` | Fix uncaught `AuthError` (`gis_routes.py:322`); resolve empty `road_corridors`/`road_segments` in live MySQL; benchmark spatial queries | Fixed `015_road_corridors.sql`, MySQL spatial index verification |
| **National GIS Page (`/gis`)** | **5. Integrated but failing** | `src/pages/gis/NationalGISPage.jsx`, `srams-gis/react/SramsGisWorkspace.jsx` | Reconcile Bearer auth (`authService.js`) with cookie auth (`/admin/login`, `/engineer/login`); fix backend `/api/v1/*` crashes | Fixed auth endpoints, fixed backend GIS `Config`, populated DB |
| **Pune Pilot Road Coverage** | **3. Partially implemented** (Static files only) | `backend/app/gis/data/pune_pmc_boundary.geojson`, `pilot/southern_pune_road_candidates.geojson` (36/50 matched OSM ways) | Import full Pune/Maharashtra OSM extract into `srams_db` and activate PMC municipality region | Fixed migrations, MySQL 8.0, Pune OSM PBF/Overpass/Ohsome extract |
| **Pan-India Road Ingestion Pipeline** | **3. Partially implemented** (Pipeline coded, no data loaded) | `backend/app/gis/importer.py`, `pbf_reader.py`, `segmentation.py`, `osm_ingestion/*` (12 modules) | Download Geofabrik India PBF (~1.72 GB) or configure Ohsome key, restore `Config.gis_*` settings, run staged batch import + promotion (`cli.py` / `osm_ingestion/cli.py`) | Fixed `012`/`015` SQL, `Config`, storage/MySQL data dir |

---

## 3. Citizen Android Application

| Feature | Status | Code Evidence | Missing Work | Dependencies |
|---|---|---|---|---|
| **MapLibre GIS Display & Corridor Search** | **3. Partially implemented** (Compiles/runs only externally; unverified build) | `srams-gis/android-app/.../MainActivity.kt`, `SramsGisClient.kt`, `SramsTileProviderManager.kt`, `AndroidMapAdapter.kt` | Install Android SDK & Gradle wrapper (`gradlew`), verify debug APK build, connect to fixed Flask `/api/v1/*` endpoints | Android SDK (`compileSdk 35`), Gradle toolchain, running backend |
| **Camera, Gallery & Image Compression** | **3. Partially implemented** | `CitizenReportActivity.kt:40-115` (`TakePicturePreview`, `GetContent`, JPEG compression < 10 MB) | Replace low-res thumbnail `TakePicturePreview` with full-res `TakePicture` (`FileProvider`) for legible AI/inspection evidence; verify on device/emulator | Android SDK, `ActivityResultContracts` |
| **GPS Coordinate, Accuracy & UTC Timestamp Capture** | **3. Partially implemented** | `MainActivity.kt:215-240` (`FusedLocationProviderClient`), `CitizenReportActivity.kt:127-138` (`Instant.now()`) | Runtime GPS permission flow verified cleanly; end-to-end device test pending | `play-services-location:21.3.0`, Android device/emulator |
| **Multipart Citizen Report Upload (`/api/v1/reports`)** | **5. Integrated but failing** | `SramsGisClient.kt:615-678,852-886`, `gis_routes.py:1596-1766` | Fix `backend/app/config.py` (`max_image_upload_bytes`, `gis_gps_*`, `gis_duplicate_radius_m`, `gis_privacy_storage_dir`) | Fixed Flask backend, reachable host URL (`SRAMS_API_BASE_URL`) |
| **Android Staff Authentication (`Admin`/`Engineer`)** | **1. Not present in app UI** (`SramsGisClient` broken) | `SramsGisClient.kt:761-822` targets `/api/departments/login` & `/api/engineers/login`; `MainActivity`/`CitizenReportActivity` never invoke login or `setAuthTokenProvider` | Add staff login screen in Android app if field engineers use Android, AND restore `/api/departments/login` & `/api/engineers/login` on backend | Backend Bearer endpoints, Android UI screens |
| **Local Report History & Status Tracking** | **1. Not present** | `CitizenReportActivity.kt:147` displays transient `submitStatusText` only; no `Room`, `SharedPreferences`, `SQLite`, or polling of `GET /api/v1/reports/<id>` | Persist submitted `report_id`s locally + implement `fetchCitizenReport(reportId)` polling screen against `GET /api/v1/reports/<report_id>` | Local Android storage (`DataStore`/`Room`), `SramsGisClient` extension |

---

## 4. AI Damage Detection & Maintenance Prioritization

| Feature | Status | Code Evidence | Missing Work | Dependencies |
|---|---|---|---|---|
| **Image Privacy Pipeline (EXIF Strip + Face/Plate Redaction)** | **5. Integrated but failing** | `backend/app/gis/privacy_service.py` (OpenCV Haar + Pillow), fail-closed test in `test_image_privacy.py`; fails in routes due to missing `Config` attrs | Restore `Config.max_image_upload_bytes` & `Config.gis_privacy_storage_dir`; apply redaction to portal `inspection_routes.py` uploads too | `opencv-python-headless`, `Pillow`, fixed `Config` |
| **YOLOv8 Pothole & Crack Detection Pipeline** | **1. Not present** | Zero `.pt`/`.onnx` models, zero YOLO/PyTorch packages in `backend/requirements.txt`; `gis_routes.py:1711-1721` only records `"citizen_issue_tag"` (`confidence=0.0`) or echoes optional JSON `detections` | Acquire/prepare annotated road-damage dataset, train YOLOv8 model, build reproducible evaluation & OpenCV preprocessing script, wire inference service asynchronously/synchronously into `POST /api/v1/reports` & `/inspections` while keeping AI vs. verified human fields distinct | Dataset, `ultralytics`/PyTorch or ONNXRuntime, `AiDetectionResult` (`009`) |
| **Road Health Index (RHI) & Priority Scoring** | **3. Partially implemented** (Citizen-report heuristic only) | `backend/app/gis/assessment_service.py` (`srams-rhi-v1`), `constants.py`; `inspections.calculated_priority` unused (`inspection_service.py`) | Incorporate road age/surface metadata, verified engineer inspections (`inspections`), and maintenance/repair history into a formal documented RHI model; reconcile `road_assessments` & `inspections.calculated_priority` | Road metadata (`road_segments`), `inspections`, `road_maintenance_actions` |
| **Maintenance Lifecycle & Queue** | **5. Integrated but failing** | `gis_routes.py:2142-2535` (`road_maintenance_actions`), `RoadInspectionPanel.jsx`, `SramsGisClient.kt:584,680,740` | Restore `Config` fields (`max_image_upload_bytes`, `gis_privacy_storage_dir`), fix `KeyError: 'auth'` in `_resolve_staff_principal_from_request`, unify engineer assignment with `engineers` (`003`) | Fixed `Config`, fixed auth, unified engineer model |
