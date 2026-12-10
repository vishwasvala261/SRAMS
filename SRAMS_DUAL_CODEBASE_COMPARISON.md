# SRAMS Dual Codebase Comparison & Integration Audit

**Generated:** 2026-12-10  
**Codebase A (Updated Implementation):** `D:\SRAMS-main` (Git branch: `main`, with uncommitted local changes)  
**Codebase B (SRAMS 1 Baseline):** `D:\SRAMS-main\SRAMS-srams1-integration-handoff\SRAMS-srams1-integration-handoff`

---

## 1. Executive Summary

Both directories contain valid, runnable SRAMS project structures sharing a common core (84 identical files, 59 modified files), but they have diverged significantly in scope:

- **Codebase A (`D:\SRAMS-main`)** is the streamlined administrative & engineer inspection portal. It adds **inspection detail views** (`AdminInspectionDetail.jsx`, `EngineerInspectionDetail.jsx`, `InspectionDetailReport.jsx`, `inspectionNavigation.js`), **unique municipal body constraints** (`008_unique_municipal_body.sql`, `governing_body_name_key` in `department.py`), and cleaner `.env` loading (`backend/.env` with `interpolate=False`).
- **Codebase B (`SRAMS 1`)** adds **152 files** not present in Codebase A, including:
  - Full **National GIS & OSM Ingestion Engine** (`backend/app/gis/*`, `backend/app/routes/gis_routes.py`, `backend/app/routes/admin_engineer_routes.py`, `backend/app/models/gis.py`, `auth_roles.py`, `gis_types.py`).
  - **Vector Tile (MVT) & Leaflet Frontend** (`leaflet`, `react-leaflet`, `leaflet.vectorgrid`, `src/components/gis/*`, `src/pages/gis/NationalGISPage.jsx`, `src/pages/admin/EngineerLogin.jsx`).
  - **Shared GIS SDK & Multi-Platform Workspace** (`srams-gis/` containing TypeScript core, React components, Kotlin Multiplatform SDK, and Android/Kotlin `CitizenReportActivity.kt` app).
  - **6 GIS Database Migrations** (`002_national_gis_schema.sql` through `008_osm_ingestion_staging.sql`).
  - **11 Additional Backend Test Suites** (`test_gis_api.py`, `test_osm_ingestion.py`, `test_national_coverage.py`, etc.).

**Critical Finding on AI Model, RHI & 60 Datasets:**
- **YOLOv8 Model / Weights / Inference Pipeline:** **Missing** in both Codebase A and Codebase B. No `.pt`, `.onnx`, `.h5`, or `ultralytics` / `yolo` references exist in either codebase.
- **Road Health Index (RHI):** **Missing** as a dedicated calculation module in both codebases (inspections and GIS road condition statuses exist, but no RHI formula/service was found).
- **60 Datasets:** **Not integrated / Missing** as a 60-dataset registry. Only `fallback_directory.py` (offline location directory) and OSM ingestion (`pune_pmc_boundary.geojson` + PBF/Overpass ingestion) exist.

---

## 2. Architecture & Feature-by-Feature Comparison

| # | Feature / Area | Codebase A (`D:\SRAMS-main`) | Codebase B (`SRAMS 1`) | Status Classification | Integration Action |
|---|---|---|---|---|---|
| 1 | **Frontend Architecture** | React 18 + Vite + Bootstrap 5.3.9. Adds `AdminInspectionDetail`, `EngineerInspectionDetail`, `InspectionDetailReport`, `inspectionNavigation.js`. | React 18 + Vite + Bootstrap 5.3.9 + `leaflet`, `react-leaflet`, `leaflet.vectorgrid`. Adds `NationalGISPage`, `EngineerLogin`, `src/components/gis/*`. | **Verified complete** (A for detail views; B for GIS) | Merge both: keep A's inspection detail pages and add B's GIS pages, components, and Leaflet dependencies. |
| 2 | **Backend Routes & Services** | Flask app factory (`backend/app/__init__.py`) with department, engineer, assignment, inspection, and web routes. | Adds `gis_routes.py`, `admin_engineer_routes.py`, `auth_service.py` (Bearer token), `SlidingWindowRateLimiter`. | **Implemented but unverified** (B's new routes) | Merge B's routes/services into A's `app/__init__.py` without removing A's existing routes. |
| 3 | **Database Schema & Migrations** | `001`–`007` + `008_unique_municipal_body.sql` (`governing_body_name_key` unique constraint). | `001`–`007` + 6 GIS migrations (`002_national_gis_schema.sql` .. `008_osm_ingestion_staging.sql`). | **Conflicting** (Migration `008_*` number collision) | Renumber B's `008_osm_ingestion_staging.sql` (or A's `008_unique_municipal_body.sql`) to `009_*` and `010_*`..`014_*` for GIS migrations. |
| 4 | **GIS, OSM, Leaflet & Vector Tiles** | Not present (placeholder dashboard map). | Full `backend/app/gis/*` (MVT tiles, `osm_ingestion/`, `pbf_reader.py`, `search_service.py`, `boundaries.py`, `regions.py`) + Leaflet frontend. | **Implemented but unverified** | Port `backend/app/gis/*`, `src/components/gis/*`, `src/services/gisService.js`, and `package.json` Leaflet deps into A. |
| 5 | **Road Segment & Boundary Management** | Not present. | `boundaries.py`, `pune_pmc_boundary.geojson`, `segmentation.py`, `national_overview.py`. | **Implemented but unverified** | Port from B. |
| 6 | **YOLOv8 Model & Inference Pipeline** | Not present. | Not present. | **Missing** | Cannot be integrated from either codebase; must be supplied separately if needed. |
| 7 | **Road Health Index (RHI)** | Not present. | Not present. | **Missing** | Cannot be integrated from either codebase. |
| 8 | **Admin Dashboard & Municipal Workflows** | `AdminDashboard.jsx`, `AdminInspections.jsx`, `AdminInspectionDetail.jsx`, `DepartmentRegistration.jsx` (with unique body check). | `AdminDashboard.jsx` integrates `gisSummary`, `assignedEngineers`, `RepairPriorityPanel` collapse, and `gisPrincipal`. | **Conflicting** | Merge B's GIS dashboard widgets into A's `AdminDashboard.jsx` while preserving A's `AdminInspectionDetail` navigation. |
| 9 | **Engineer Auth, Inspection & Maintenance** | Cookie + CSRF session auth (`AuthenticationService`). Adds `EngineerInspectionDetail.jsx`. | Adds `auth_service.py` (Bearer token + `auth_roles.py`), `EngineerLogin.jsx` (`/gis/engineer-login`), `maintenance_migration.py`. | **Conflicting** (Dual auth models) | Preserve A's cookie+CSRF auth for web portal; add B's Bearer-token `AuthService` alongside it for GIS/mobile APIs. |
| 10 | **Citizen Reporting & Android/Kotlin App** | Not present. | `srams-gis/android-app/` (`MainActivity.kt`, `CitizenReportActivity.kt`) + `srams-gis/kotlin/`. | **Implemented but unverified** | Copy `srams-gis/` workspace into A. |
| 11 | **60 Datasets Integration** | Not present (only `fallback_directory.py`). | Not present (only `fallback_directory.py` + OSM ingestion). | **Missing** | Document as missing/unimplemented; do not fabricate status. |
| 12 | **API Contracts & Auth Compatibility** | Cookie-based `/api/*` contracts. | Adds `srams-gis/contracts/index.ts` & JSON schema + Bearer-token `/api/gis/*` contracts. | **Partially implemented** | Keep A's `/api/*` contracts intact; add B's `/api/gis/*` and `srams-gis/contracts/`. |
| 13 | **Shared GIS SDK & Reusable Components** | Not present. | `srams-gis/` (TS core, React components, Kotlin SDK, demo, host-consumer example). | **Implemented but unverified** | Copy `srams-gis/` into A. |
| 14 | **Dependencies, Config & Env** | `backend/.env` with `interpolate=False`; `requirements.txt` has `Pillow`, `sqlalchemy>=2.0.0`. | `config.py` hardcodes `D:\Siddhant_SY_VIT\EDI_1\env\.env`; `requirements.txt` adds `geopandas`, `shapely`, `pyproj`, `mapbox-vector-tile`, `opencv-python-headless`, `pyarrow`, `networkx`, `protobuf`, `pyogrio`. | **Conflicting** (`config.py` env path) | **Keep A's `config.py` `.env` loading** (do NOT overwrite with B's hardcoded `D:\Siddhant_SY_VIT\...` path). Merge B's `requirements.txt` GIS packages. |
| 15 | **Tests, Build & Deployment** | 4 backend test files (`test_assignment_integration_api.py`, `test_id_generation.py`, `test_inspection_api.py`, `test_registration_api.py`). | 15 backend test files + `srams-gis/tests/*.test.mjs` + `src/__tests__/gisFrontend.test.mjs` + `verify-kotlin.ps1`. | **Verified complete** (A's tests) / **Unverified** (B's tests) | Merge all test suites and run `pytest`, `npm run build`, and `srams-gis` tests after integration. |

---

## 3. Critical Conflicts & Risks to Review Before Integration

1. **Configuration (`backend/app/config.py`)**: Codebase B hardcodes `EXTERNAL_ENV_PATH = Path(r"D:\Siddhant_SY_VIT\EDI_1\env\.env")`. **Risk:** Overwriting A's `config.py` would break local `.env` loading. **Resolution:** Keep A's `backend/.env` loading with `interpolate=False`, and only add any new GIS config keys from B.
2. **Database Migrations (`backend/migrations/`)**: Both A and B have a `008_*.sql` file (`008_unique_municipal_body.sql` in A vs `008_osm_ingestion_staging.sql` in B), and B has `002_`–`006_` GIS migrations that share numeric prefixes with `002_admin_sessions.sql`–`006_inspections.sql`. **Resolution:** Renumber B's GIS migrations sequentially (`009_` through `014_`) so `init_db.py` / migration runners execute deterministically without collisions.
3. **Authentication (`authService.js` & `backend/app/__init__.py`)**: A uses HTTP-only cookie + CSRF (`AuthenticationService`). B adds `AuthService` (Bearer token) and imports `srams-gis/core/authClient.ts` into `src/services/authService.js`. **Resolution:** Keep A's cookie+CSRF web portal auth intact and wire B's `AuthService` as a complementary service for `/api/gis/*` and Android/Kotlin clients.
4. **Uncommitted Local Changes in Codebase A**: `git status` shows modified files in A (`department.py`, `department_routes.py`, `registration_service.py`, `test_registration_api.py`, `DepartmentRegistration.jsx`, `registrationService.js`, `008_unique_municipal_body.sql`). **Resolution:** Commit or stash these on a new `srams-integrated` branch before merging B's files.

---

## 4. Recommended Integration Strategy

1. **Create integration branch:** `git checkout -b srams-integrated` from `main` (preserving `main` and `SRAMS-srams1-integration-handoff`).
2. **Preserve A's core:** Keep `backend/app/config.py` (`.env` loading), `008_unique_municipal_body.sql`, `department.py` unique constraint, and `InspectionDetail` pages.
3. **Port B's GIS & Mobile stack:**
   - Copy `backend/app/gis/`, `backend/gis/`, `backend/app/models/{auth_roles,gis,gis_types}.py`, `backend/app/routes/{gis_routes,admin_engineer_routes}.py`, `backend/app/services/auth_service.py`, `backend/app/utils/rate_limit.py`.
   - Copy `srams-gis/`, `src/components/gis/`, `src/pages/gis/`, `src/pages/admin/EngineerLogin.jsx`, `src/services/gisService.js`.
   - Renumber and copy B's 6 GIS migrations (`009_`–`014_`).
4. **Merge shared files:** `backend/app/__init__.py`, `backend/requirements.txt`, `package.json`, `src/App.jsx`, `src/services/authService.js`, `src/pages/admin/AdminDashboard.jsx`.
5. **Verify:** Run `pytest`, `npm run build`, and `srams-gis` tests, then produce `SRAMS_INTEGRATION_REPORT.md` and push `srams-integrated` for PR review.
