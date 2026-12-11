# SRAMS — Master Codebase Forensic Audit

**Audit Target:** `<EDI_1>\SRAMS-main-final\SRAMS-main`
**Audit Type:** Strictly Read-Only Codebase & Environment Assessment
**Repository Snapshot State:** Post-handover merge without `.git`, `node_modules/`, `.venv/`/`venv/`, `.env`, or compiled build outputs. Includes an embedded archive `SRAMS-srams1-integration-handoff.zip` (1,704,856 bytes) and extracted directory `SRAMS-srams1-integration-handoff/`.

---

## 1. Executive Verdict

The `SRAMS-main` codebase is **partially implemented and currently broken at key backend/frontend integration boundaries**. Substantial domain modules exist on disk—including a Flask + SQLAlchemy backend, an 18-module React frontend shell, a standalone `srams-gis` package (TypeScript core, modular React-Leaflet GIS components, Kotlin SDK, and Citizen Android app), 15 SQL migrations, 19 Python test files (`123` `def test_` functions), 5 `.mjs` frontend/contract test suites (`29` tests), and 1 Kotlin SDK test file—but a **regression-prone partial merge** between the original municipal portal (`SRAMS-main`) and the GIS subsystem (`SRAMS-srams1-integration-handoff`) left critical runtime crashes, dropped routes, hardcoded UI placeholders, unexecuted migrations, empty database state, and zero AI/YOLOv8 implementation.

Four structural realities define the codebase today:

1. **Broken Backend Merge (`Config`, Extension Keys, Missing Routes):** `backend/app/config.py` dropped 15 GIS, privacy, upload, rate-limiting, and ingestion attributes required by `backend/app/routes/gis_routes.py`. `backend/app/__init__.py` registers extension `"auth_service"` instead of `"auth"`, omits the `rate_limiter` `before_request` hook, omits `"Authorization"` from CORS `Access-Control-Allow-Headers`, duplicates `/api/admin/engineers`, and omits Bearer login/logout/provisioning routes (`/api/departments/login`, `/api/departments/engineers`, `/api/engineers/login`). `department_routes.py` crashes with `KeyError: 'db'`.
2. **GIS Data & Database Not Operational Locally:** MySQL 8.0 (`mysql.exe Ver 8.0.46`) is installed on the host, but TCP port `127.0.0.1:3306` is closed, `.env` is absent, no database schema or road geometry is loaded, and migrations `012` and `015` contain `utf8mb4_0900_ai_ci` vs `utf8mb4_unicode_ci` foreign-key collation mismatches (`ERROR 3780` on clean MySQL 8.0 execution). Pune road data exists only as static pilot artifacts (`backend/app/gis/data/`).
3. **Disconnected Feature Subsystems:** Portal `engineers` (`003`) + `inspections` (`006`) + `inspection_assignments` (`007`) are disconnected from GIS `civil_engineers` (`012`) + `road_assessments` (`009`) + `road_maintenance_actions` (`012`/`013`). Admin Dashboard GIS mounts `<GISMap>` directly inside `DashboardMapWorkspace.jsx` (not `<SramsGisWorkspace>`) with empty hardcoded `RepairPriorityPanel`, `notifications={[]}`, and uncounted `RoadSummaryCards`. Four Admin sidebar menu items do nothing and four Engineer sidebar routes render `<EngineerModulePlaceholder />`.
4. **YOLOv8 AI & True Road Health Index (RHI) Are Absent:** Zero `.pt`/`.onnx` model weights, datasets, training pipelines, or `ultralytics`/YOLO dependencies exist. `"srams-rhi-v1"` in `backend/app/gis/assessment_service.py` is only a weighted priority heuristic over citizen reports and road class.

---

## 2. Complete Repository Architecture

| Top-Level Path | Role | Stack / Contents | Current Runtime Status |
|---|---|---|---|
| `src/` | Municipal Web Portal UI | React 18, Vite 6, React-Leaflet, Bootstrap 5 | Unbuildable locally without `npm install`; partial pages & empty dashboard widgets |
| `srams-gis/` | Reusable Pan-India GIS SDK, React Workspace, Kotlin SDK & Android App | TypeScript, React-Leaflet, MapLibre Android SDK, Kotlin/Gradle, Node `--test` | Core contracts/unit checks pass via Node 24 (`29/29` mocked tests); Kotlin/Android unbuildable locally without Gradle native runtime & Android SDK |
| `backend/app/` | Flask Application Core, Blueprints, Models, Services & GIS Pipeline | Python, Flask 3, SQLAlchemy 2.0, PyMySQL, Shapely, PyProj, Protobuf, OpenCV, Pillow | Runtime crashes on GIS upload/tile/Bearer routes (`Config` / `KeyError`); no Python `.venv` or running MySQL |
| `backend/migrations/` | MySQL 8.0 Spatial & Relational DDL (`001`–`015`) | Raw SQL scripts (`utf8mb4_unicode_ci` + mismatched `utf8mb4_0900_ai_ci`) | Not applied; `012` & `015` have FK collation errors; `007`/`008`/`013` non-idempotent |
| `backend/app/gis/data/` | Static Pune Pilot Artifacts | `pune_pmc_boundary.geojson`, 50-road `southern_pune_road_candidates.*` (36 matched OSM roads) | Static reference files; not ingested into DB |
| `backend/tests/` | Automated Backend Test Suite | 19 `test_*.py` modules (`123` `test_*` functions found) | Blocked by missing Python env; multiple GIS/security/config tests would fail on current `Config` & routes |
| `srams-gis/tests/`, `tests/`, `src/__tests__/` | Frontend & Contract JS Test Suites | 5 `.mjs` suites (`29` tests total using `node:test`) | All 29 mocked unit/contract/static tests pass under Node `v24.19.0` |
| `backend/storage/inspections/` & `Testing storage/` | Sample JPEGs & Prior Local Test Inspection Captures | 5 source images in `Testing storage/`, 23 copies across 5 `INSP-*` dirs | Static test images copied by an earlier developer; DB records absent locally |
| `SRAMS-srams1-integration-handoff/` & `.zip` | Historical Pre-Merge GIS Handoff Snapshot | Unmerged `config.py`, `department_routes.py`, `engineer_routes.py`, etc. | Reference evidence explaining dropped features in `SRAMS-main` |

---

## 3. Existing Implementation Inventory

### 3.1 Frontend (`src/` & `srams-gis/`)

* **Entrypoint & Routing (`src/main.jsx`, `src/router.jsx`, `src/App.jsx`):** Uses a custom `window.history.pushState` / `popstate` router (`src/router.jsx`) rather than `react-router-dom`. Mounts `AuthProvider` (Admin cookie session) and `EngineerAuthProvider` (Engineer cookie session).
* **Public & National GIS Routes:**
  * `/` (`HomePage.jsx`): Landing page, interactive role switcher (`RoleSection.jsx` with Admin and Civil Engineer portals), and project architecture overview.
  * `/gis` (`NationalGISPage.jsx`): Mounts `<SramsGisWorkspace>` inside `<Navbar>` shell. **Critical bug:** authenticates strictly via `verifyCurrentSession()` (`srams-gis/core/authClient.ts` reading `sessionStorage` Bearer token), while its `"Admin Sign-In"` button navigates to `/admin/login` (which sets an HTTP-only cookie, never writing a Bearer token). Consequently, staff logging in through `/admin/login` or `/engineer/login` stay unauthenticated on `/gis`.
  * `/gis/engineer-login` (`src/pages/admin/EngineerLogin.jsx`): Separate placeholder/legacy engineer login screen distinct from `/engineer/login`.
* **Administration Portal (`src/pages/admin/`):**
  * Implemented flows: `/admin/register` (`DepartmentRegistration.jsx`), `/admin/login` (`AdminLogin.jsx` — cookie + CSRF), `/admin/portal` (`AdminPortal.jsx`), `/admin/engineers` (`EngineerManagement.jsx`), `/admin/inspections` (`AdminInspections.jsx`), `/admin/inspections/schedule` (`AdminScheduleInspection.jsx`), `/admin/inspections/:id` (`AdminInspectionDetail.jsx`).
  * `/admin/dashboard` (`AdminDashboard.jsx`): 749-line container wiring `/api/v1/gis/principal`, `<DashboardMapWorkspace>`, parent-road & segment search (`roadSearchUtils.js`), `<RoadDetailDrawer>`, and `<RoadInspectionPanel>`. **Critical gaps found in `AdminDashboard.jsx`:**
    * Line 383: `notifications={[]}` (hardcoded empty despite `listAdminNotifications` existing in `src/services/notificationService.js`).
    * Lines 393–623: Mounts `<GISMap>` via `DashboardMapWorkspace.jsx` rather than `<SramsGisWorkspace>`. Omits `activeCoverageRegions`, passes empty citizen `reports`, omits legend/filters/map controls. Furthermore, `DashboardMapWorkspace.jsx` refuses to mount `<GISMap>` at all unless `gisContext?.gis_configured && gisContext?.initial_viewport` are truthy (displaying `"GIS coverage is not yet configured for your department."` with zero basemap).
    * Line 624: `<RepairPriorityPanel records={[]} />` is hardcoded empty.
    * Line 627: `<RoadSummaryCards />` receives no `countsByPriority` prop, hiding all numeric KPIs (`RoadSummaryCard.jsx`).
    * Line 739: `<RoadInspectionPanel>` receives no `assignedEngineers` array, falling back to manual text entry (`ENG-...`).
  * **Dead Navigation (`src/components/admin/dashboard/NavigationMenu.jsx`):** `road-management`, `maintenance`, `complaints`, and `reports-analytics` omit `path`, making clicks no-ops (`AdminDashboard.jsx:340`).
* **Engineer Portal (`src/pages/engineer/`):**
  * Implemented flows: `/engineer/login` (`EngineerLogin.jsx`), `/engineer/dashboard` (`EngineerDashboard.jsx`), `/engineer/details` (`EngineerDetails.jsx`), `/engineer/notifications` (`EngineerNotifications.jsx`), `/engineer/inspections/scheduled` (`MyScheduledInspections.jsx`), `/engineer/inspections` (`MyInspections.jsx`), `/engineer/inspections/new` (`NewInspectionSelection.jsx`), `/engineer/inspections/new/:assignmentId` (`NewInspection.jsx`), `/engineer/inspections/:inspectionId` (`EngineerInspectionDetail.jsx`).
  * **Placeholders (`src/App.jsx:168-198`):** `/engineer/assessment`, `/engineer/reports`, `/engineer/complaints`, and `/engineer/maintenance` render `<EngineerModulePlaceholder />` (`"Planned Engineering Workflow"`).

### 3.2 Backend (`backend/app/`)

* **Application Factory (`backend/app/__init__.py`):** Creates Flask app, loads `Config`, initializes `Database`, `DirectoryService`, `RegistrationService`, `AuthenticationService`, `EngineerAuthService`, `AuthService`, `RateLimiter`, registers 10 blueprints, and injects manual CORS headers on `@app.after_request`.
* **Registered Blueprints & Regressions:**
  1. `location_routes.py` (`/api/locations/*`): LGD hierarchy states/districts/body types/bodies.
  2. `department_routes.py` (`/api/departments/*`): Only `/register`, `/check-municipal-body`, and `GET ""` remain. `GET ""` (line 85) accesses `current_app.extensions["srams"]["db"]`, throwing `KeyError: 'db'` (registered key is `"database"`). Bearer endpoints `/login`, `/me`, `/logout`, `/engineers`, `/engineers/<id>/status` from the handoff are absent.
  3. `auth_routes.py` (`/api/auth/login`, `/me`, `/logout`, `/api/admin/portal`): Admin cookie-session authentication + CSRF.
  4. `engineer_auth_routes.py` (`/api/engineer/auth/login`, `/me`, `/logout`, `/api/engineer/details`): Engineer cookie-session authentication + CSRF against `engineers` (`003`).
  5. `engineer_routes.py` & `admin_engineer_routes.py`: **Duplicate registration** (`app/__init__.py:173,178`), both bound to `/api/admin/engineers`. No `/api/engineers/login|me|logout` routes exist for `civil_engineers`.
  6. `assignment_routes.py`: `/api/admin/roads/lookup` (bridges portal scheduling to GIS `road_segments`), `/api/admin/inspections/assignments*`, `/api/admin/notifications*`, `/api/engineer/inspections/assignments*`, `/api/engineer/notifications*`.
  7. `inspection_routes.py`: Portal inspection lifecycle (`init`, `road-status`, `draft`, `photos`, `submit`, admin list/detail/photo view) storing files directly under `backend/storage/inspections/`.
  8. `gis_routes.py` (`/api/v1/*`, 25 endpoints, 2,536 lines): Regions, BBOX/corridor segment search, national overview, coverage, summary, MVT vector tiles, citizen reports + preview, staff GIS principal, inspections (GIS `RoadMaintenanceAction`), maintenance queue/update, and evidence preview.
  9. `web_routes.py`: SPA fallback serving Vite `dist/` when built.

### 3.3 Android & Kotlin SDK (`srams-gis/kotlin/` & `srams-gis/android-app/`)

* **`srams-gis/kotlin/` SDK:** Defines version `1.0.0` contracts (`SramsGisContracts.kt`), HTTP client (`SramsGisClient.kt`), tile fallback manager (`SramsTileProviderManager.kt`), GPS location bridge (`SramsLocationBridge.kt`), coverage resolver (`SramsCoverageResolver.kt`), and MapLibre adapter (`AndroidMapAdapter.kt`).
* **`srams-gis/android-app/` (Citizen Reporting App):**
  * `MainActivity.kt` configures MapLibre + OSM/MapTiler tiles + `SramsTileProviderManager`, polls GPS via `FusedLocationProviderClient` (`PRIORITY_HIGH_ACCURACY`), queries `/api/v1/road-segments/search`, displays MVT layers, and launches `CitizenReportActivity` with `EXTRA_LAT`, `EXTRA_LON`, `EXTRA_ACCURACY_M`, `EXTRA_BEARING_DEG`.
  * `CitizenReportActivity.kt` integrates `TakePicturePreview` camera capture, `GetContent` gallery picker, JPEG re-encoding (<10 MB), `Instant.now()` UTC timestamps, GPS accuracy validation via `SramsLocationBridge.isUsableForRoadMatch`, and multipart submission via `gisClient.submitCitizenReport(...)`.
  * **Android Gaps Found:** Operates strictly unauthenticated (never calls `setAuthTokenProvider` or login APIs; SDK login methods target `/api/departments/login` and `/api/engineers/login` which do not exist in Flask); persists **zero** report history or status polling locally (`Room`, `SharedPreferences`, `SQLite` absent — only updates `binding.submitStatusText` transiently); server `POST /api/v1/reports` currently crashes with `AttributeError` on `Config`.

### 3.4 AI Damage Detection & Road Health Index (RHI)

* **YOLOv8 / AI Pipeline:** **Completely absent.** Repository-wide searches and `backend/requirements.txt` confirm no `.pt` or `.onnx` weights, no `ultralytics`, `torch`, `torchvision`, or `onnxruntime` dependencies, no training/evaluation scripts, and no labeled pothole/crack datasets.
  * When `POST /api/v1/reports` is submitted with an `issue_type`, `gis_routes.py:1711-1721` inserts a dummy `AiDetectionResult` row with `model_version="citizen_issue_tag"` and `confidence=0.0`. Optionally, the JSON payload accepts pre-computed `"detections"` directly from a caller (`detections_input = data.get("detections")`).
  * `backend/app/gis/privacy_service.py` uses `opencv-python-headless` Haar cascades strictly for **face/license-plate redaction** and `Pillow` for EXIF removal—not damage inference.
* **Road Health Index (`backend/app/gis/assessment_service.py`):** Implements `ASSESSMENT_ALGORITHM_VERSION = "srams-rhi-v1"`:
  $$\text{priority\_score} = \text{round}\big((\text{condition\_weight} \times 60.0) + (\text{road\_importance} \times 25.0) + \min(\text{valid\_report\_groups} \times 5.0,\ 15.0),\ 2\big)$$
  * Uses only deduplicated citizen report `AiDetectionResult` severity/confidence and OSM `highway` importance weights (`constants.py`).
  * **Missing factors:** Does **not** incorporate road age, surface type/condition decay, maintenance history (`road_maintenance_actions`), traffic/AADT, or verified portal inspections (`inspections` table, whose `calculated_priority` column is never written).

---

## 4. Major Findings (Severity Ranked)

### Critical (Stops Core Runtime Execution)
1. **15 Dropped `Config` Attributes Crash GIS Endpoints (`backend/app/config.py`):** Every call to `/api/v1/gis/tiles/...` (unauthenticated branch), `/api/v1/reports` (POST + preview), `/api/v1/road-segments/.../inspections`, and `/api/v1/maintenance/.../evidence` raises `AttributeError` (`max_image_upload_bytes`, `gis_tile_cache_seconds`, `gis_privacy_storage_dir`, `gis_gps_max_accuracy_m`, `gis_gps_match_max_distance_m`, `gis_duplicate_radius_m`).
2. **Broken Extension Key Lookups (`KeyError`):**
   * `gis_routes.py:1947`: `_resolve_staff_principal_from_request` accesses `current_app.extensions["srams"]["auth"]`, crashing every Bearer-authenticated GIS call (`KeyError: 'auth'`).
   * `department_routes.py:85`: `list_departments` accesses `current_app.extensions["srams"]["db"]`, crashing department lookup by governing body (`KeyError: 'db'`).
3. **Missing Bearer Auth & Staff Routes (`SRAMS-srams1-integration-handoff` Regression):** `/api/departments/login`, `/me`, `/logout`, `/api/departments/engineers`, and `/api/engineers/login`, `/me`, `/logout` are absent from `SRAMS-main`, breaking `srams-gis/core/authClient.ts`, `NationalGISPage.jsx`, Android SDK staff auth, and `test_security_and_workflows.py`.
4. **MySQL 8.0 Schema Collation Crash (`ERROR 3780`):** Migrations `012_roles_inspections_and_tokens.sql` (`civil_engineers`) and `015_road_corridors.sql` (`road_corridors`) specify `COLLATE=utf8mb4_0900_ai_ci` on foreign keys referencing `departments` (`001`) and `admin_regions` (`009`), both declared `COLLATE=utf8mb4_unicode_ci`.

### High (Breaks Integration & Multi-User Workflows)
5. **Uncaught `AuthError` on Public GIS Reads (`gis_routes.py:322,1455,1564`):** Calling `_resolve_staff_principal_from_request(optional=True)` outside `try/except AuthError` triggers HTTP 500 when an expired/malformed Bearer token is present.
6. **Disabled Rate Limiting (`backend/app/__init__.py`):** `RateLimiter` is instantiated and stored in `extensions["srams"]["rate_limiter"]` without registering a `@app.before_request` hook.
7. **Incomplete CORS Headers (`backend/app/__init__.py:132-134`):** `Access-Control-Allow-Headers` omits `Authorization`, blocking cross-origin Bearer clients (`srams-gis` standalone demo or mobile webviews).
8. **Duplicate Blueprint Prefix (`backend/app/__init__.py:173,178`):** `engineer_routes.bp` and `admin_engineer_routes.bp` both register under `/api/admin/engineers`.
9. **Split Staff & Inspection Data Architecture:** Portal inspections (`engineers` -> `inspections` -> `inspection_assignments`) and GIS road maintenance (`civil_engineers` -> `road_maintenance_actions` -> `road_assessments`) operate in parallel silos without mutual synchronization.
10. **Broken Frontend Dashboard & GIS Integration:** `AdminDashboard.jsx` mounts `<GISMap>` directly inside `DashboardMapWorkspace.jsx` with empty `RepairPriorityPanel`, empty notifications, hidden KPI counts, no citizen reports/legend/filters/coverage overlay, and no basemap when `gis_configured` is false. `NationalGISPage.jsx` cannot reuse cookie sessions from `/admin/login` or `/engineer/login`.
11. **Stale Migration Runners & Non-Idempotent DDL:** `backend/app/gis/migrate.py`, `roles_migration.py`, and `maintenance_migration.py` still reference pre-renumbered filenames (`002_`, `003_`, `005_`, `006_`). `007`, `008`, and `013` use unguarded `ALTER TABLE` statements that fail on re-run.

### Medium (Missing Capabilities & Operational Hygiene)
12. **Zero AI Damage Inference:** YOLOv8 pothole/crack detection is absent; only manual `"citizen_issue_tag"` tagging and optional pre-computed JSON detections exist.
13. **Portal Inspection Photo Privacy Bypass:** Citizen GIS uploads pass through EXIF stripping + Haar blur (`privacy_service.py`), whereas `inspection_routes.py` saves portal inspection photographs directly to `backend/storage/inspections/` unredacted.
14. **Four Admin & Four Engineer Navigation Items Non-Functional:** Admin sidebar links lack routes; Engineer `/assessment`, `/reports`, `/complaints`, `/maintenance` render placeholders.
15. **Android Persistence & Auth Gaps:** Android app neither persists submitted report IDs/statuses locally nor polls `GET /api/v1/reports/<id>`.
16. **Test vs. Implementation Drift:** `backend/tests/test_config_env.py` asserts `EXTERNAL_ENV_PATH = Path(r"<EDI_1>\env\.env")` and `override=False`, while `backend/app/config.py` loads `backend/.env` with `override=True`.

---

## 5. Module Dependency Map

```text
[Browser: src/pages/admin/AdminDashboard.jsx]
   ├── Cookie Auth (/api/auth/*) ──> backend/app/services/authentication_service.py ──> [admin_sessions, administrators]
   ├── Portal Inspections/Assignments (/api/admin/*) ──> inspection_routes, assignment_routes
   │      └── /api/admin/roads/lookup ──> road_lookup_service.py ──> [road_segments, road_way_metadata]
   └── GIS Panel (DashboardMapWorkspace.jsx -> srams-gis/react/GISMap.jsx)
          └── createGisClient() ──> /api/v1/gis/principal, /road-segments*, /gis/tiles/*
                 ├── CRASHES on missing Config attrs (MVT unauth, reports, inspections)
                 └── CRASHES on KeyError: 'auth' if Bearer header supplied

[Browser: src/pages/gis/NationalGISPage.jsx]
   ├── AuthCheck: authService.js -> srams-gis/core/authClient.ts (sessionStorage Bearer ONLY)
   │      ├── Calls MISSING /api/departments/login & /api/engineers/login -> 404
   │      └── Cookie login from /admin/login invisible to NationalGISPage
   └── Workspace: srams-gis/react/SramsGisWorkspace.jsx -> createGisClient() ──> /api/v1/*

[Android App: srams-gis/android-app -> srams-gis/kotlin SramsGisClient.kt]
   ├── MapLibre + SramsTileProviderManager ──> /api/v1/gis/tiles/{z}/{x}/{y}.mvt + OSM/MapTiler
   ├── FusedLocationProviderClient + Camera/Gallery ──> CitizenReportActivity.kt
   └── Multipart POST /api/v1/reports ──> CRASHES on backend Config.max_image_upload_bytes (AttributeError)
```

---

## 6. Discrepancies vs. Prior Documentation

Historical reports in `SRAMS-main/` (`SRAMS_INTEGRATION_REPORT.md`, `SRAMS_ADMIN_DASHBOARD_GIS_IMPLEMENTATION_REPORT.md`, etc.) are **out of date or inaccurate** relative to the current repository contents:
* Claimed full integration verification conflicts with missing `Config` GIS fields, `KeyError: 'auth'`, `KeyError: 'db'`, missing Bearer auth endpoints, and `test_gis_api.py` / `test_security_and_workflows.py` referencing unmerged APIs.
* Claimed dashboard GIS parity conflicts with `AdminDashboard.jsx` mounting `<GISMap>` directly inside `DashboardMapWorkspace.jsx` rather than `<SramsGisWorkspace>`, leaving `RepairPriorityPanel`, notifications, legend, filters, and priority KPI counts unwired or empty.
