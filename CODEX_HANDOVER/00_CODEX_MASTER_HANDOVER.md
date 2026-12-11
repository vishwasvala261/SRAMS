# 00 — SRAMS Complete Technical Handover for OpenAI Codex

**Project:** AI-Powered Smart Road Asset & Maintenance Management System (SRAMS)
**Active Working Root:** `<EDI_1>\SRAMS-main-final\SRAMS-main`
**Untouched Original Backup:** `<EDI_1>\SRAMS-main-final\SRAMS-main-orig-backup`
**External Env File:** `<EDI_1>\env\.env` (secrets redacted; read only by config loader)
**Python Runtime (Backend + GIS + YOLOv8):** `<EDI_1>\tmp_yolo_venv\Scripts\python.exe`
**Live Database:** MySQL `8.0.46` (`127.0.0.1:3306`, schema `srams_db`, InnoDB external tablespaces on `<configured-external-tablespace>\srams_db`)
**Status Vocabulary Used Across All Docs:** `IMPLEMENTED` | `TESTED` | `VERIFIED` | `DEMONSTRATED` | `BLOCKED` | `NOT STARTED` | `UNKNOWN`

---

## 1. Executive Summary

SRAMS has been recovered from an interrupted multi-branch merge across React/Vite frontend, Flask backend, MySQL spatial GIS, Kotlin SDK / Android reporting app, YOLOv8 damage detection (`rdd2022_yolov8s.pt`), and multi-factor Road Health Index (`srams-rhi-v2`).

### What Works Right Now
* **Backend Core, Auth, Portal & GIS APIs (`TESTED` / `VERIFIED`):** All `172/172` backend `pytest` tests pass (`SQLite` test suite + real non-mocked `Ultralytics` YOLOv8s inference test). Live Flask (`backend/run.py`) boots cleanly against live MySQL `8.0.46` (`srams_db`) when `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` and serves `/`, `/gis`, `/api/locations/health`, `/api/v1/gis/summary`, `/api/v1/gis/coverage`, `/api/v1/road-segments`, `/api/v1/road-segments/<id>`, `/api/v1/road-segments/search`, and MVT vector tiles (`/api/v1/gis/tiles/14/11552/7334.mvt`).
* **Frontend Web Portal (`IMPLEMENTED` / `TESTED`):** `npm run build` succeeds (`183` modules, `dist/` populated) and `29/29` Node tests pass (`srams-gis/tests/*`, `tests/roadSearch.test.mjs`, `src/__tests__/gisFrontend.test.mjs`).
* **Pune Road Geometry & `<= 100 m` Segmentation (`VERIFIED` on Live MySQL):** Live `srams_db` already contains `7,719` `admin_regions`, `132,307` segmented Pune `road_segments` (`0.461 m`–`99.993 m`, mean `53.25 m`, `7,045.36 km` across `53,574` primary OSM ways, SRID `4326`, spatial indexes), `132,307` `road_segment_sources`, and `5,670` `road_way_metadata`, with `Pune Municipal Corporation` (`e4e01bd6-d38c-4336-b773-7e127167eac9`) set `active`.
* **YOLOv8 Damage Detection (`TESTED`):** `backend/app/gis/ai_damage_service.py` runs `dronefreak/rdd2022-yolov8s` (`longitudinal_crack`, `transverse_crack`, `alligator_crack`, `pothole`) cleanly inside `POST /api/v1/reports` and `POST /api/v1/ai/detect-damage`, keeping citizen tags (`citizen_issue_tag`, `confidence=0.0`), AI predictions (`yolov8s-rdd2022`), and engineer inspections strictly separate.
* **Road Health Index (`srams-rhi-v2`) (`TESTED`):** `backend/app/gis/assessment_service.py` (`compute_segment_rhi_breakdown`, `recalculate_segment_assessment`) scores health (`0–100`, grade `A–F`) independently from maintenance urgency (`priority_score` `0–100`) and exposes factor breakdowns via `/api/v1/road-segments/<id>` and `RoadInspectionPanel.jsx`.
* **Kotlin Shared GIS SDK (`TESTED`):** Compiles cleanly and passes JVM unit tests via `srams-gis/scripts/verify-kotlin.ps1` (`BUILD SUCCESSFUL`).

### What Is Blocked or Remaining
1. **Live MySQL Schema Migrations (`BLOCKED — Awaiting Execution After User Authorization Boundary`):** Live `srams_db` currently has `17` tables and still lacks `15` tables across `002`–`007`, `014`, `015` (plus `008` & `015` columns) and parent corridor linkage (`road_corridors` backfill = `0` done). Also `4` empty (`0`-row) portal tables (`departments`, `department_id_counters`, `administrators`, `civil_engineers`) have `utf8mb4_0900_ai_ci` collation whereas `srams_db` and GIS tables use `utf8mb4_unicode_ci`.
2. **Pre-015 Bug in `RoadLookupService` (`IMPLEMENTED` bug / `NOT TESTED` against pre-015 MySQL):** `backend/app/services/road_lookup_service.py` queries `select(RoadSegment, RoadWayMetadata)` without `road_segment_load_options(session)` — fixed automatically once `015_road_corridors.sql` adds `road_segments.road_id` or if patched to use `road_segment_load_options`.
3. **Reusable Inspection Location Picker (`NOT STARTED`):** Neither `AdminScheduleInspection.jsx` nor `NewInspection.jsx` yet includes a map-based road/pin selector saving `latitude`/`longitude`/`segment_id`/`match_distance_m` on `inspection_assignments` and `inspections` (`006`/`007` only store plain text `road_id`, `road_name`, `location`). Note: Adding coordinate/segment columns to `006`/`007` will require a **separate future DB migration approval** beyond `002`–`008`, `014`, `015`.
4. **Android APK Build (`BLOCKED` Locally):** `ANDROID_HOME` is absent on this Windows host; `:android-app` APK cannot compile locally without Android SDK (compileSdk `35`).

---

## 2. System Architecture Snapshot

| Layer | Technology | Entry Points |
|---|---|---|
| Web Frontend | React `18.3.1`, Vite `6.4.6` / `^6.0.5`, Leaflet `^1.9.4`, React-Leaflet `^4.2.1`, `leaflet.vectorgrid` `^1.3.0`, Bootstrap `^5.3.9` | `index.html`, `src/main.jsx`, `src/App.jsx`, `src/router.jsx` |
| Shared GIS Package | ES/TS core + React components + JSON Schema + Kotlin SDK (`srams-gis`) | `srams-gis/core/gisClient.ts`, `srams-gis/contracts/index.ts`, `srams-gis/react/SramsGisWorkspace.jsx`, `srams-gis/kotlin/...` |
| Backend Web / REST / MVT | Python `3.14.3`, Flask `3.1.3`, SQLAlchemy `2.0.59`, PyMySQL `1.2.4`, Shapely `2.2.0`, PyProj `3.8.0`, `mapbox-vector-tile` `2.2.0` | `backend/run.py`, `backend/app/__init__.py`, `backend/app/routes/*` |
| AI / Computer Vision | PyTorch `2.15.0` CPU, Ultralytics `8.4.233`, OpenCV `4.14.0.94`, `onnxruntime` `1.32.0` (installed; ONNX export blocked by Windows App Control) | `backend/app/gis/ai_damage_service.py`, `backend/ai_models/rdd2022_yolov8s.pt`, `backend/app/gis/privacy_service.py` |
| Citizen Mobile App | Kotlin + Android Gradle (`compileSdk 35`, `minSdk 24`), MapLibre `11.6.1`, Play Services Location `21.3.0` | `srams-gis/android-app/.../MainActivity.kt`, `CitizenReportActivity.kt`, `ReportHistoryStore.kt` |
| Database | MySQL `8.0.46` (`127.0.0.1:3306`, schema `srams_db`, InnoDB external storage `<configured-external-tablespace>\srams_db`) | `backend/init_db.py`, `backend/migrations/001`–`015` |

---

## 3. Critical Warnings & Preservation Rules for Codex

1. **No Git in Active Folder (`IMPLEMENTED` via backup comparison):** `<EDI_1>\SRAMS-main-final\SRAMS-main` does **not** have a `.git` folder (`GIT_IN_PARENT: False`). Always preserve `<EDI_1>\SRAMS-main-final\SRAMS-main-orig-backup` untouched as the fallback baseline! (Only the sibling legacy folder `<EDI_1>\SRAMS-main\SRAMS-main` contains `.git` on branch `srams1-integration-handoff`).
2. **Startup Auto-DDL Hazard (`backend/run.py`):** `run.py` runs `ensure_mysql_database_and_tables(url)` on import unless `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0`. Set `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` whenever starting Flask for read-only inspection prior to running approved DB steps!
3. **Always Back Up Before Touching `srams_db`:** Take a `mysqldump` backup to `<backup-directory>\` before executing even the pre-approved migrations (`002`–`008`, `014`, `015`, collation alignment of the 4 empty auth tables, and `backfill-corridors --apply`).
4. **Disk Space on `C:` vs `D:`:** `C:` had ~`2.34 GB` (`2,515,005,440 B`) free earlier vs `D:` ~`268.5 GB` (`288,355,250,176 B`). Always route pip caches/temp (`PIP_CACHE_DIR`, `TMP`, `TEMP`) and dumps/GIS data to `D:`.
5. **Pre-Approved DB Boundary:** Only `002`–`008`, `014`, `015`, harmonizing the 4 named empty portal tables (`departments`, `department_id_counters`, `administrators`, `civil_engineers`) to `utf8mb4_unicode_ci`, and `backfill-corridors --apply` are pre-authorized. **Any new columns/tables** (e.g., lat/lon/segment coordinates on `inspection_assignments`/`inspections` for the Location Picker) MUST receive separate explicit approval first.

---

## 4. Next Steps Summary

1. Read `01`–`06` and verify workspace files match without reverting uncommitted work (`17` added including `.pytest_cache`, `0` deleted, `45` modified files vs backup).
2. Execute `mysqldump` backup of `srams_db` -> align the `4` empty `0`-row portal tables (`utf8mb4_0900_ai_ci` -> `utf8mb4_unicode_ci`) -> run `002`–`008`, `014`, `015` -> run `backfill-corridors --dry-run` then `--apply`.
3. Verify live MySQL portal registration, admin/engineer auth, and `/api/v1/roads` corridors.
4. Design and get separate approval (if DB schema changes) before adding the shared reusable **Inspection Location Picker**.
5. Fix `RoadLookupService` pre-015 resilience + complete live MySQL E2E verification + Android APK build where Android SDK is available.
