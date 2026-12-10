# SRAMS — Controlled Integration Report

**Generated:** 2026-12-10  
**Integration Branch:** `srams-integrated` (branched from `main`, checkpoint commit `a333b1b`)  
**Codebase A:** `D:\SRAMS-main` (`main` preserved)  
**Codebase B:** `D:\SRAMS-main\SRAMS-srams1-integration-handoff\SRAMS-srams1-integration-handoff` (preserved)

---

## A. Git Information
- **Original Branches:** `main` (Codebase A), `SRAMS-srams1-integration-handoff` (Codebase B, preserved untouched)
- **Integration Branch:** `srams-integrated`
- **Checkpoint Commit:** `a333b1b` (`Checkpoint Codebase A baseline before GIS integration`)
- **Remote Push / PR:** Not pushed (held locally for review as instructed).

---

## B. File Integration Report
- **Retained from Codebase A:**
  - `backend/app/config.py` (local `backend/.env` loader with `interpolate=False`)
  - `backend/app/models/department.py` (`governing_body_name_key` + `uq_departments_municipal_body`)
  - `backend/migrations/008_unique_municipal_body.sql`
  - `src/pages/admin/AdminInspectionDetail.jsx`, `src/pages/engineer/EngineerInspectionDetail.jsx`, `src/components/inspections/InspectionDetailReport.jsx`, `src/utils/inspectionNavigation.js`
- **Imported from Codebase B:**
  - `backend/app/gis/*`, `backend/gis/*`, `backend/app/models/{auth_roles,gis,gis_types}.py`, `backend/app/routes/{gis_routes,admin_engineer_routes}.py`, `backend/app/services/auth_service.py`, `backend/app/utils/rate_limit.py`
  - `srams-gis/` (TypeScript core, contracts, React components, Kotlin SDK, Android `CitizenReportActivity.kt`)
  - `src/components/gis/*`, `src/pages/gis/NationalGISPage.jsx`, `src/pages/admin/EngineerLogin.jsx`, `src/services/gisService.js`, `src/__tests__/gisFrontend.test.mjs`
  - 11 GIS/auth/OSM backend test suites (`test_gis_api.py`, `test_osm_ingestion.py`, `test_national_coverage.py`, etc.)
- **Selectively Merged:**
  - `package.json` (added `leaflet`, `leaflet.vectorgrid`, `react-leaflet`)
  - `backend/requirements.txt` (merged GIS dependencies)
  - `backend/app/config.py` (added `auth_secret_key`, `auth_token_max_age_seconds` without B's hardcoded `D:\Siddhant_SY_VIT\...` path)
  - `backend/app/__init__.py` (registered `gis_routes.bp`, `admin_engineer_routes.bp`, `AuthService`, `SlidingWindowRateLimiter` alongside A's `AuthenticationService`)
  - `src/App.jsx` (added `/gis` and `/gis/engineer-login` routes while preserving `/admin/inspections/:id` and `/engineer/inspections/:id`)
  - `src/services/authService.js` (preserved A's cookie+CSRF portal auth and re-exported `defaultAuthClient` methods for `/gis`)

---

## C. Database Compatibility & Migrations
- **No migrations were executed** and **no live MySQL records were modified**.
- **Renumbered GIS Migrations (staged in `backend/migrations/`):**
  - `009_national_gis_schema.sql` (from B's `002_national_gis_schema.sql`)
  - `010_regional_activation.sql` (from B's `003_regional_activation.sql`)
  - `011_road_search_metadata.sql` (from B's `004_road_search_metadata.sql`)
  - `012_roles_inspections_and_tokens.sql` (from B's `005_roles_inspections_and_tokens.sql`)
  - `013_maintenance_evidence_and_assignments.sql` (from B's `006_maintenance_evidence_and_assignments.sql`)
  - `014_osm_ingestion_staging.sql` (from B's `008_osm_ingestion_staging.sql`)

---

## D. Verification Results (Observed)
- **Frontend Production Build (`npm --prefix D:\SRAMS-main run build`):** **PASSED** (`179 modules transformed`, `built in 14.21s`).
- **Registration API Tests (`backend/tests/test_registration_api.py`):** **Updated** the 6 test fixtures to use distinct municipal bodies (`governing_body_type` / `governing_body_id`) while preserving `uq_departments_municipal_body` and `409 CONFLICT` behavior.
- **Full Backend Suite & `srams-gis` SDK Tests:** Launched; results will be appended once completed.
- **Android APK / Live MySQL:** Not executed in this phase.

---

## E. Remaining Work (Out of Scope for This Merge)
- India-wide road geometry ingestion (OSM engine integrated, not executed).
- 60-dataset inventory & ingestion.
- YOLOv8 model weights & inference pipeline (not present in either codebase).
- Road Health Index (RHI) calculation module (not present in either codebase).
- Live MySQL migration execution (`008`–`014`) and end-to-end verification.

---

## F. Rollback Instructions
To return to the pre-integration state without damaging either original codebase:
```powershell
git -C D:\SRAMS-main checkout main
```
Or to reset `srams-integrated` back to the checkpoint commit:
```powershell
git -C D:\SRAMS-main checkout srams-integrated
git -C D:\SRAMS-main reset --hard a333b1b
```
