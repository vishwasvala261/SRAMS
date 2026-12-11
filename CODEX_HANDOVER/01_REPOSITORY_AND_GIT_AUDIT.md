# 01 — Repository & Git Modification Audit

## 1. Git & Version Control State (`VERIFIED`)

| Path Check | Git Present? | Notes |
|---|---|---|
| `<EDI_1>\SRAMS-main-final\SRAMS-main` (active working tree) | **No** (`fatal: not a git repository`) | Extracted project tree without `.git`; `.gitignore` is present (`8` lines). |
| `<EDI_1>\SRAMS-main-final` (parent) | **No** (`GIT_IN_PARENT: False`) | Contains `SRAMS-main` and `SRAMS-main-orig-backup`. |
| `<EDI_1>\SRAMS-main\SRAMS-main` (sibling folder) | **Yes** (`GIT_IN_SIBLING: True`) | Read-only check shows branch `srams1-integration-handoff...origin/srams1-integration-handoff`, HEAD `5b2adc6 chore: upload SRAMS 1 integration handoff baseline`, untracked `.aiexclude`, `.geminiignore`, `GEMINI.md`. Do **not** develop inside that sibling directory; active work is strictly `SRAMS-main-final\SRAMS-main`. |

Because the active project has no `.git`, exact changes were verified deterministically by diffing `<EDI_1>\SRAMS-main-final\SRAMS-main` against the untouched handover baseline `<EDI_1>\SRAMS-main-final\SRAMS-main-orig-backup` (excluding `node_modules`, `dist`, `.gradle`, `build`, `__pycache__`, `.vite`, `Testing storage`).

---

## 2. Exact Diff Summary vs Untouched Backup (`VERIFIED`)

* **Added Files:** `17` (`12` source/doc/model/test files + `5` generated `.pytest_cache` files)
* **Deleted Files:** `0`
* **Modified Files:** `45` files (**`+2,609` insertions / `-567` deletions**)
*(Note: Earlier workspace historical reference of `~54 files (+4,170/-609)` came from pre-recovery snapshot/sibling state; current exact diff in active tree vs `SRAMS-main-orig-backup` is `17` added + `45` modified, `+2,609 / -567` across tracked source/config/doc files.)*

### Added Files (`17`)

| Category | File Path (Relative to `SRAMS-main`) | Purpose / Status |
|---|---|---|
| Status / Handover Docs | `SRAMS_EMERGENCY_EXECUTION_STATUS.md` | Live sprint board (`IMPLEMENTED`/`VERIFIED`) — preserve |
| Final Report | `SRAMS_FINAL_IMPLEMENTATION_REPORT.md` | Technical completion report — preserve |
| AI Model Weights & Sample | `backend/ai_models/rdd2022_yolov8s.pt` (`22,521,194 B`) | Pre-trained RDD2022 YOLOv8s weights (`VERIFIED` runtime) — preserve |
| AI Metadata | `backend/ai_models/rdd2022_yolov8s.meta.json` | Model names (`D00`/`D10`/`D20`/`D40` / crack & pothole) + `imgsz=640` — preserve |
| AI Test Photo | `backend/ai_models/rdd2022_showcase.jpg` (`566,370 B`) | Sample RDD2022 road damage image used by non-mocked pytest — preserve |
| Backend AI Module | `backend/app/gis/ai_damage_service.py` | Modular Ultralytics / ONNX / OpenCV DNN inference (`TESTED`) — preserve |
| Backend GIS Backfill | `backend/app/gis/corridor_backfill.py` | Idempotent `road_corridors` backfill utility (`TESTED` on SQLite, `dry_run` checked on MySQL) — preserve |
| Backend Tests | `backend/tests/test_ai_damage_detection.py`, `backend/tests/test_rhi_v2.py` | Unit + API tests (`8/8` passing) — preserve |
| Android Persistence & Storage | `srams-gis/android-app/app/src/main/java/com/srams/android/ReportHistoryStore.kt`, `srams-gis/android-app/app/src/main/res/xml/file_paths.xml` | `SharedPreferences` local report history + camera `FileProvider` paths (`IMPLEMENTED`, APK unbuilt) — preserve |
| Frontend Engineer GIS Page | `src/pages/engineer/EngineerGisWorkspacePage.jsx` | Replaces placeholder routes with live `<SramsGisWorkspace>` — preserve |
| Tooling Cache (Temporary) | `backend/.pytest_cache/*` (`5` files) | Generated pytest cache (safe to clean/ignore) |

### Modified Files (`45`, grouped by logical module)

| Module | File | Line Diff | Summary of Changes |
|---|---|---|---|
| Backend Core / Config | `backend/app/__init__.py` | `+44/-2` | Dual extension keys (`auth`/`auth_service`, `database`/`db`), `@app.before_request` rate limiting, CORS headers (`Authorization`, `X-CSRF-Token`), `RoadLookupService` DB injection |
| | `backend/app/config.py` | `+167/-31` | Restored external `.env` loading, `build_migration_database_url()`, 15+ GIS/privacy/AI config fields |
| | `backend/app/database.py` | `+5/-0` | `DISABLE_SQLALCHEMY_CEXT_RUNTIME=1` on `win32` |
| | `backend/requirements.txt` | `+4/-0` | Documented `onnxruntime`, `ultralytics`, `torch` AI deps |
| Backend Routes & Services | `backend/app/routes/department_routes.py` | `+139/-3` | Restored `/login`, `/me`, `/logout`, `/engineers` (GET/POST), `/engineers/<id>/status` |
| | `backend/app/routes/engineer_routes.py` | `+59/-96` | Restored `/api/engineers/login|me|logout`; removed duplicate `/api/admin/engineers` |
| | `backend/app/routes/assignment_routes.py` | `+1/-52` | Simplified `/api/admin/roads/lookup` to delegate to `RoadLookupService` |
| | `backend/app/routes/gis_routes.py` | `+201/-44` | Optional auth guards, pre-015 `RoadSegment.road_id` safety, `ai_damage_service` integration, `POST /api/v1/ai/detect-damage`, `rhi` exposure |
| | `backend/app/services/auth_service.py` | `+51/-22` | Unified `Engineer` (`003`) & `CivilEngineer` (`012`) Bearer verify |
| | `backend/app/services/engineer_service.py` | `+29/-2` | Synced `CivilEngineer` mirror provisioning with `Engineer` |
| | `backend/app/services/inspection_service.py` | `+310/-1` | Added `_compute_inspection_priority` and `_sync_inspection_to_gis` updating GIS segments when matched |
| | `backend/app/services/road_lookup_service.py` | `+225/-57` | Internal `road_segments` + `road_way_metadata` lookup (`_lookup_internal_gis`) — *Note: lacks pre-015 `road_segment_load_options`* |
| GIS & RHI Engine | `backend/app/models/gis.py` | `+34/-2` | `RoadCorridor` collate `utf8mb4_unicode_ci`; `has_road_corridor_schema`, `road_segment_load_options`, `safe_segment_road_id` |
| | `backend/app/gis/constants.py` | `+16/-1` | `ASSESSMENT_AI_ESTIMATED`, `RHI_WEIGHTS`, `AI_DAMAGE_MODEL_VERSION`, `ASSESSMENT_ALGORITHM_VERSION="srams-rhi-v2"` |
| | `backend/app/gis/assessment_service.py` | `+384/-110` | Implemented `compute_segment_rhi_breakdown()` and upgraded `recalculate_segment_assessment()`; added pre-015 load options |
| | `backend/app/gis/cli.py` | `+20/-0` | Added `backfill-corridors --dry-run|--apply` subcommand |
| Migrations & DB Tools | `backend/init_db.py` | `+131/-1` | Restored `verify_mysql_connectivity`, `inspect_pending_migrations`, `road_segments.road_id` incremental check |
| | `backend/app/gis/migrate.py`, `roles_migration.py`, `maintenance_migration.py` | `+4/-4` | Fixed SQL filenames (`009_`, `010_`, `012_`, `013_`) |
| | `backend/migrations/007..015.sql` (`007`, `008`, `012`, `013`, `015`) | `+75/-26` | Made `007`, `008`, `013` idempotent; fixed `012`/`015` collations (`utf8mb4_unicode_ci` for `015`) |
| Backend Tests | `backend/tests/conftest.py`, `test_gis_pipeline.py`, `test_registration_api.py`, `test_road_corridors.py` | `+27/-9` | Restored `FakeDirectory.BODIES`; fixed enum inputs & `015` collation test matching live `009`/`srams_db` |
| Frontend Web & GIS React | `src/App.jsx` | `+5/-5` | Replaced 4 placeholder engineer routes with `EngineerGisWorkspacePage` |
| | `src/pages/admin/AdminDashboard.jsx`, `DashboardMapWorkspace.jsx`, `RoadSummaryCards.jsx` | `+216/-40` | Live KPIs, priority rows, notification badge, GIS map fallback, preserved corridor drawer |
| | `src/pages/gis/NationalGISPage.jsx`, `src/services/engineerAuthService.js` | `+87/-11` | Cookie + Bearer `/api/v1/gis/principal` auth unification & CSRF helper |
| | `srams-gis/react/CitizenReportForm.jsx`, `ReportHistoryPanel.jsx`, `RoadInspectionPanel.jsx` | `+74/-1` | UI cards/pills for AI detections & explainable RHI v2 factors |
| Contracts / Kotlin / Android | `srams-gis/contracts/index.ts` | `+43/-0` | Added `AiDetectionItem`, `RhiFactorItem`, `RhiBreakdown` optional interfaces |
| | `srams-gis/kotlin/.../{SramsGisContracts.kt, SramsGisClient.kt}`, `SramsGisSdkTest.kt` | `+73/-7` | Added `fetchCitizenReport()`, `AiDetectionItem` parsing & unit tests |
| | `srams-gis/android-app/.../{AndroidManifest.xml, CitizenReportActivity.kt, activity_report.xml}` | `+185/-40` | `TakePicture` full-res capture via `FileProvider`, `1920px` compression, `ReportHistoryStore`, AI summary |

---

## 3. Generated Artifacts & External Directories

| Item | Location | Handling Guidance |
|---|---|---|
| Node dependencies & prod bundle | `SRAMS-main/node_modules/`, `SRAMS-main/dist/` | `dist/` is built from current source (`1.61 kB` `index.html`, JS/CSS bundles) and served directly by Flask; rebuild cleanly via `npm run build` after any UI edit. |
| Kotlin Gradle build outputs | `SRAMS-main/srams-gis/kotlin/build/`, `.gradle/` | Compiled JAR + test cache (`verify-kotlin.ps1` exits `0`). |
| External Python venvs | `<EDI_1>\tmp_yolo_venv\` (active full backend+ML) & `<EDI_1>\SRAMS-main\SRAMS-main\.venv\` (legacy sibling without torch/ultralytics) | Use **`tmp_yolo_venv\Scripts\python.exe`** for running backend, pytest, and YOLO inference. |
| External Scratch / Pip Temp | `<EDI_1>\tmp_pip` | Temporary pip download dir kept on `D:` to protect `C:` disk space. |
| Untouched Baseline | `<EDI_1>\SRAMS-main-final\SRAMS-main-orig-backup` | **NEVER modify or delete.** |

---

## 4. Essential Directories & Entry Points

* **Frontend Entry Points:** `src/main.jsx` -> `src/App.jsx` (`BrowserRouter`-like `src/router.jsx`), shared GIS workspace at `srams-gis/react/SramsGisWorkspace.jsx`.
* **Backend Entry Points:** `backend/run.py` -> `backend/app/__init__.py` (`create_app()`) -> Blueprints (`routes/auth_routes.py`, `department_routes.py`, `admin_engineer_routes.py`, `engineer_auth_routes.py`, `engineer_routes.py`, `inspection_routes.py`, `assignment_routes.py`, `location_routes.py`, `registration_routes.py`, `gis_routes.py`, `web_routes.py`).
* **GIS CLI Entrypoint:** `backend/app/gis/cli.py` (prefer `python -m app.gis.cli ...` over legacy thin shim `backend/gis/cli.py`).
* **AI Weights Folder:** `backend/ai_models/` (`rdd2022_yolov8s.pt`, `rdd2022_yolov8s.meta.json`, `rdd2022_showcase.jpg`).
* **SQL Migrations Folder:** `backend/migrations/001_initial_schema.sql` through `015_road_corridors.sql`.
