# SRAMS — Pre-Integration Technical Validation

**Generated:** 2026-12-10  
**Codebase A:** `D:\SRAMS-main` (branch `main`, uncommitted local changes preserved)  
**Codebase B:** `D:\SRAMS-main\SRAMS-srams1-integration-handoff\SRAMS-srams1-integration-handoff`  
**Status:** Pre-integration validation complete. No branches created, no application files modified, no migrations executed.

---

## 1. Six-Test Failure Analysis (`backend/tests/test_registration_api.py`)

All 6 failures in Codebase A (`107 passed, 6 failed` out of 113) occur in `test_registration_api.py`:
1. `test_serial_increments_for_same_prefix_and_day`
2. `test_serial_grows_beyond_99_without_reset`
3. `test_same_ddmm_in_a_later_year_never_reuses_an_id`
4. `test_administration_ids_unique_across_departments`
5. `test_same_password_gives_different_hashes`
6. `test_concurrent_registrations_never_share_a_department_id`

### Root Cause
- **Why HTTP 409 occurs:** Codebase A introduced `uq_departments_municipal_body` (`state_code`, `district_id`, `governing_body_type`, `governing_body_name_key`) in `backend/app/models/department.py` and `backend/migrations/008_unique_municipal_body.sql`.
- **Business rule:** Yes, this reflects an intended business rule—a municipal body can only be registered once per state, district, and body type.
- **Registration service:** `registration_service.py` correctly catches the duplicate municipal body and returns `409 CONFLICT` with `DUPLICATE_DEPARTMENT`.
- **Test fixtures:** The 6 failing tests call `post(client, ...)` with only `official_email` and `department_name` overridden, reusing the same default municipal body (`Pune Municipal Corporation`).
- **Concurrency:** `test_concurrent_registrations_never_share_a_department_id` spawns 12 threads all registering the same municipal body; 1 succeeds (`201`) and 11 correctly receive `409 CONFLICT`.

### Proposed Resolution (Do Not Apply Yet)
- Update the 6 tests in `test_registration_api.py` to pass distinct `governing_body_id` / `district_id` / `governing_body_type` values when registering multiple departments (and for `test_serial_*`, vary `governing_body_type` or `district_id` as appropriate, or test serial increment via `department_id_counters` / distinct bodies).
- Keep `uq_departments_municipal_body` and `008_unique_municipal_body.sql`.

---

## 2. Migration Compatibility Report

### Complete Inventory & Collisions
**Codebase A (`backend/migrations/`):**
- `001_initial_schema.sql` through `007_inspection_assignments.sql`
- `008_unique_municipal_body.sql` (alters `departments` to add `governing_body_name_key` and `uq_departments_municipal_body`)

**Codebase B (`backend/migrations/`):**
- `001_initial_schema.sql` through `007_inspection_assignments.sql` (identical core)
- `002_national_gis_schema.sql` (creates 10 GIS tables)
- `003_regional_activation.sql` (alters 2 tables)
- `004_road_search_metadata.sql` (alters 1 table)
- `005_roles_inspections_and_tokens.sql` (creates 3 tables)
- `006_maintenance_evidence_and_assignments.sql` (alters 1 table)
- `008_osm_ingestion_staging.sql` (creates `osm_ingestion_batches`, `osm_ingestion_cells`, `osm_staged_ways`)

### Collisions & Dependencies
- **Filename Collisions:** `008_unique_municipal_body.sql` (A) vs `008_osm_ingestion_staging.sql` (B). Additionally, B's `002_`–`006_` GIS migrations share numeric prefixes with A's `002_`–`006_` core migrations.
- **Schema Object Collisions:** None detected between A's `008_unique_municipal_body.sql` and B's GIS tables.
- **Safe Proposed Migration Sequence:**
  1. `001_initial_schema.sql` .. `007_inspection_assignments.sql` (shared core)
  2. `008_unique_municipal_body.sql` (from A)
  3. `009_national_gis_schema.sql` (renamed from B's `002_national_gis_schema.sql`)
  4. `010_regional_activation.sql` (renamed from B's `003_regional_activation.sql`)
  5. `011_road_search_metadata.sql` (renamed from B's `004_road_search_metadata.sql`)
  6. `012_roles_inspections_and_tokens.sql` (renamed from B's `005_roles_inspections_and_tokens.sql`)
  7. `013_maintenance_evidence_and_assignments.sql` (renamed from B's `006_maintenance_evidence_and_assignments.sql`)
  8. `014_osm_ingestion_staging.sql` (renamed from B's `008_osm_ingestion_staging.sql`)

---

## 3. Authentication Compatibility Report

### Codebase A (Web Portal: Cookie + CSRF)
- **Login / Session:** `AuthenticationService` creates server-side sessions (`admin_sessions`, `engineer_sessions`) with HTTP-only cookies (`credentials: 'include'`) and CSRF tokens.
- **Logout / Revocation:** Server-side session invalidation.
- **Role & Jurisdiction:** Enforced via session principal (`admin` vs `engineer`) and `department_id`.

### Codebase B (GIS & Mobile: Bearer Token + `srams-gis/core/authClient.ts`)
- **Login / Token:** `AuthService` (`backend/app/services/auth_service.py`) issues signed Bearer tokens (`auth_roles.py`) for `/api/gis/*` and `admin_engineer_routes.py`.
- **Android / Kotlin:** `srams-gis/kotlin/` and `srams-gis/android-app/` (`CitizenReportActivity.kt`) authenticate against the GIS/API endpoints using `SramsGisClient.kt`.

### Coexistence Strategy
- Keep Codebase A's HTTP-only cookie + CSRF `AuthenticationService` for all existing `/api/*` portal routes.
- Register Codebase B's `AuthService` alongside it in `backend/app/__init__.py` for `/api/gis/*` and mobile/Android clients.
- In `src/services/authService.js`, keep A's cookie-based `AuthApiError` and portal methods intact, and re-export `srams-gis/core/authClient.ts` helpers only for `NationalGISPage` / `EngineerLogin`.

---

## 4. Configuration Merge Plan

- **Retain Codebase A's `backend/app/config.py` loader:** Uses `os.path.join(BACKEND_DIR, ".env")` with `load_dotenv(..., interpolate=False, override=True)` so `$` in passwords/keys is preserved literally.
- **Reject Codebase B's hardcoded path:** Do **not** import `EXTERNAL_ENV_PATH = Path(r"D:\Siddhant_SY_VIT\EDI_1\env\.env")` from B.
- **Merge GIS env vars:** Add any GIS-specific environment variables from B (e.g., `AUTH_SECRET_KEY`, `AUTH_TOKEN_MAX_AGE_SECONDS`, tile/OSM config) into A's `config.py` and `backend/.env.example` using `os.getenv(...)` with safe defaults.

---

## 5. File-Wise Integration Plan

- **Retain from A:**
  - `backend/app/config.py`, `backend/.env`, `backend/migrations/008_unique_municipal_body.sql`
  - `backend/app/models/department.py` (`governing_body_name_key` + `uq_departments_municipal_body`)
  - `src/pages/admin/AdminInspectionDetail.jsx`, `src/pages/engineer/EngineerInspectionDetail.jsx`, `src/components/inspections/InspectionDetailReport.jsx`, `src/utils/inspectionNavigation.js`
- **Import from B:**
  - `backend/app/gis/*`, `backend/gis/*`, `backend/app/models/{auth_roles,gis,gis_types}.py`
  - `backend/app/routes/{gis_routes,admin_engineer_routes}.py`, `backend/app/services/auth_service.py`, `backend/app/utils/rate_limit.py`
  - `srams-gis/` (entire shared SDK, React components, Kotlin SDK, Android app)
  - `src/components/gis/*`, `src/pages/gis/NationalGISPage.jsx`, `src/pages/admin/EngineerLogin.jsx`, `src/services/gisService.js`
  - Renumbered GIS migrations (`009_`–`014_`) and B's 11 backend test files
- **Selectively Merge:**
  - `backend/app/__init__.py`, `backend/requirements.txt`, `package.json`
  - `src/App.jsx`, `src/services/authService.js`, `src/pages/admin/AdminDashboard.jsx`

---

## 6. Risk Assessment & Blockers

1. **Missing AI Model / RHI / 60 Datasets:** Neither codebase contains YOLOv8 weights/pipeline, RHI calculation, or a 60-dataset registry. These cannot be integrated from A or B.
2. **Migration Numbering:** Must renumber B's GIS migrations (`009_`–`014_`) before any database migration run.
3. **Uncommitted Changes in A:** Must be committed to `srams-integrated` before copying B's files.

---

## 7. Recommended Implementation Sequence

1. Create `srams-integrated` branch from `main` and commit A's uncommitted changes.
2. Copy B's standalone GIS/SDK/Android files and renumbered migrations (`009_`–`014_`).
3. Selectively merge `config.py`, `app/__init__.py`, `requirements.txt`, `package.json`, `App.jsx`, `authService.js`, and `AdminDashboard.jsx`.
4. Fix the 6 `test_registration_api.py` fixtures for `uq_departments_municipal_body`.
5. Run `pytest`, `npm run build`, and `srams-gis` tests, then generate `SRAMS_INTEGRATION_REPORT.md` and push `srams-integrated`.
