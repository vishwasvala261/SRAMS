# 04 — Testing & Build Verification Status

All verification rows below distinguish **current observed runs in this workspace** from historical handover docs and identify **SQLite (`in-memory / tmp_path`)** vs **live MySQL `8.0.46` (`srams_db`)** execution.

---

## 1. Current Verification Matrix

| Check / Area | Command Run | Latest Result | Count / Scope | Environment / Backend Used | Status |
|---|---|---|---|---|---|
| **Backend Complete Pytest Suite** | `<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q -W ignore::DeprecationWarning` | **PASSED** (`exit 0`, ~`70 s`) | `21` files / `172/172` passed (`0` failed, `0` skipped) | SQLite temp DB (`tests/conftest.py`) + local Ultralytics PyTorch CPU | `TESTED` (SQLite) |
| **YOLOv8 Inference & AI API Suite** | `...python.exe -m pytest tests\test_ai_damage_detection.py -v` | **PASSED** | `5/5` passed (includes **real non-mocked** inference on `rdd2022_yolov8s.pt` + `rdd2022_showcase.jpg` & mocked API persistence test) | SQLite + real `Ultralytics 8.4.233` (`PyTorch 2.15.0+cpu`) | `TESTED` |
| **Road Health Index (`srams-rhi-v2`) & Corridor Backfill** | `...python.exe -m pytest tests\test_rhi_v2.py -v` | **PASSED** | `3/3` passed (`8/8` combined AI+RHI in `4.26 s`) | SQLite | `TESTED` |
| **Authentication, Dept, Engineer, Security & Workflows** | Included in `172`-test `pytest` run (`test_authentication_api.py`, `test_department_auth.py`, `test_engineer_authentication_api.py`, `test_engineer_management_api.py`, `test_security_and_workflows.py`, `test_gate_b_integration.py`) | **PASSED** | Covered inside `172/172` | SQLite | `TESTED` (Not yet run against live `srams_db`) |
| **Inspection & Assignment Workflows** | Included in `172`-test `pytest` run (`test_inspection_api.py` `7` passed, `test_assignment_integration_api.py`) | **PASSED** | Covered inside `172/172` | SQLite | `TESTED` (Missing `006`/`007` on live `srams_db`) |
| **GIS Pipeline, MVT Tiles, Corridors & Search** | Included in `172`-test `pytest` run (`test_gis_api.py`, `test_gis_pipeline.py`, `test_osm_ingestion.py`, `test_national_coverage.py`, `test_road_corridors.py`, `test_road_search_enrichment.py`, `test_search_and_performance.py`) | **PASSED** | Covered inside `172/172` | SQLite + Shapely/PyProj | `TESTED` |
| **Frontend JS Contracts, Core, React & Search** | `node --test srams-gis\tests\contracts.test.mjs srams-gis\tests\core.test.mjs srams-gis\tests\react.test.mjs tests\roadSearch.test.mjs src\__tests__\gisFrontend.test.mjs` | **PASSED** (`exit 0`, `325.17 ms`) | `29/29` passed (`0` failed, `0` skipped) | Node `v24.19.0` | `TESTED` |
| **Frontend Production Bundle** | `npm run build` (`vite build`) | **PASSED** (`exit 0`, `1.84 s`) | `183` modules transformed -> `dist/` | Vite `6.4.6` / Node `v24.19.0` *(1 pre-existing esbuild CSS minifier warning at `styles:7289`)* | `VERIFIED` |
| **Kotlin Shared GIS SDK (`:kotlin`)** | `powershell -ExecutionPolicy Bypass -File srams-gis\scripts\verify-kotlin.ps1` | **PASSED** (`exit 0`, `24 s`) | `4` Gradle tasks executed (`compileKotlin`, `jar`, `compileTestKotlin`, `test`) | Java `17.0.20`, Gradle `9.2.0` | `TESTED` |
| **Android Application Build (`:android-app`)** | *Checked via `verify-kotlin.ps1` + inspection* | **NOT BUILT / BLOCKED** | `Android SDK: NOT_CONFIGURED` | No `ANDROID_HOME` / SDK 35 on host | `BLOCKED` |
| **Live MySQL Schema & Spatial Data Check** | Read-only SQL + `verify_mysql_connectivity` + `inspect_pending_migrations` + `inspect_corridor_backfill_plan` | **VERIFIED** | `17` live tables, `7,719` regions, `132,307` segments (`0.461`–`99.993 m`), `0` corridor links | Live MySQL `8.0.46` (`127.0.0.1:3306`, `srams_db`) | `VERIFIED` Read-Only |
| **Live MySQL + Flask Server HTTP Smoke Probe** | `backend/run.py` (`SRAMS_AUTO_SCHEMA_BOOTSTRAP=0`, port `5055`) | **PASSED** (`exit 0`) | `/api/locations/health` (`200`), `/` (`200`), `/gis` (`200`), `/api/v1/gis/summary` (`200`, `3893.6 ms` cold / `16.5 ms` warm), `/api/v1/gis/coverage` (`200`, `1281.3 ms`), `/api/v1/road-segments?bbox=...` (`200`, `35.8 ms`), `/api/v1/road-segments/<id>` (`200`), `/api/v1/road-segments/search?q=Fergusson` (`200`, `2856.3 ms`), `/api/v1/gis/tiles/14/11552/7334.mvt` (`200`, `182,520 B`, `818.4 ms` cold / `14.1 ms` warm) | Live MySQL `8.0.46` + Flask `3.1.3` + built `dist/` | `VERIFIED` Read-Only |
| **End-to-End Authenticated Live MySQL Flow** *(Register -> Login -> Admin Schedule -> Citizen AI Photo Upload -> Engineer Inspection -> Dashboard RHI Check)* | *Cannot execute yet* | **BLOCKED** | Requires pending additive DB tables (`002`–`008`, `014`, `015`) + empty auth-table collation alignment on `srams_db` | Blocked pending approved live MySQL execution | `BLOCKED` |

---

## 2. Important Env / Test Observations for Codex

1. **`pytest` Deprecation Warnings:** Without `-W ignore::DeprecationWarning`, `mapbox_vector_tile` emits `22` `DeprecationWarning` lines regarding `shapely.ops.transform`. No functional failure occurs.
2. **Legacy Sibling `.venv` vs `tmp_yolo_venv`:** Do **not** run tests with `<EDI_1>\SRAMS-main\SRAMS-main\.venv`; it lacks `torch` and `ultralytics` (`requirements.txt` + ML stack live cleanly inside `<EDI_1>\tmp_yolo_venv\Scripts\python.exe`).
3. **Host Consumer Example (`srams-gis/examples/host-consumer/verify-host.mjs`):** Not executed in this session (`UNKNOWN` current status).
4. **Live Browser UI E2E Test:** No automated headless Playwright/Cypress browser test ran against the running Vite/Flask UI; verification consisted of `npm run build`, Node DOM/module tests, and Flask HTTP API probes.
