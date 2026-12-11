# SRAMS Phase 3C.1 — Browser Verification Report

**Date:** 2026-12-11  
**Result:** Local Edge browser E2E passed; production/live-data/Android acceptance remains pending.

## Scope and safety

- Active project: `<EDI_1>\SRAMS-main-final\SRAMS-main`.
- Edge 158.0.4370.61 ran headlessly through Playwright 1.66.0 against loopback Vite and Flask servers.
- `scripts/run_e2e_backend.py` constructs the backend with an explicit SQLite URL, asserts SQLite before startup, and keeps each browser-run DB under `%TEMP%\srams-test-tmp\phase3c1\`. Schema bootstrap was enabled only for that throwaway SQLite DB; `DB_MIGRATION_ENABLED=false`.
- Auth account and session were created locally in the disposable DB. The citizen report API response, OSM road search/preview, manual validation, and nearest-road unmatched response were intercepted by Playwright fixtures where stated below.
- No Aiven or local MySQL connection, `.env` read/write, production account, assignment submission, report persistence, migration, OSM provider request, import, corridor backfill, or Android build occurred.

## Browser scenario

Command: `npm run test:e2e -- --reporter=line`  
Result: **1 passed, 0 failed, 0 skipped**, 16.8 seconds.

The real Edge page exercised:

1. Public home render.
2. Invalid administrator credentials displaying an error, then a test account login to the isolated backend.
3. Admin dashboard render, reload/session retention, and layout checks at 1440×900, 768×1024 and 390×844. No horizontal overflow was detected.
4. Inspection schedule required-field validation; mocked OSM preview with dashed orange styling; real map click; intercepted jurisdiction validation returned HTTP 200; intercepted nearest-road response returned unmatched; the UI showed blank road and segment IDs and required manual confirmation. No assignment was submitted because the disposable department had no active engineer.
5. `/gis` render and the actual isolated backend summary/coverage/MVT calls, plus desktop/tablet/mobile layout checks. The unaffiliated region returned a consistent zero-value summary contract.
6. Citizen image extension validation, synthetic PNG input, mocked 503 submit failure display, then a mocked success/AI summary response. The `/api/v1/reports` call was intercepted; no report was written.
7. Admin logout.

## Browser diagnostics and artifacts

Final artifact directory: `%TEMP%\srams-test-tmp\phase3c1-artifacts\run-2026-12-11T07-19-05.060Z\`

It contains 11 PNG screenshots and `browser-issues.json`:

- `home-desktop-1440x900.png`
- `dashboard-desktop-1440x900.png`, `dashboard-tablet-768x1024.png`, `dashboard-mobile-390x844.png`
- `inspection-osm-preview-desktop.png`, `inspection-schedule-mobile-390x844.png`
- `gis-desktop-1440x900.png`, `gis-tablet-768x1024.png`, `gis-mobile-390x844.png`
- `citizen-ai-fixture-response.png`, `synthetic-road-fixture.png`

Observed browser diagnostics:

- Uncaught page errors: **0**.
- Console error-level messages: **11** (expected unauthenticated/invalid-auth 401 responses plus the deliberately mocked 503 citizen-report response).
- App API errors: **10 × 401** auth probes/invalid login and **1 × 503** test fixture; no unexpected API failure was observed.
- Failed requests: **17**, all `net::ERR_ABORTED` during page navigation or component unmount.
- External requests intercepted: **77** to OSM tile and font origins. OSM imagery was replaced with a transparent local fixture; no external requests were forwarded.

The test browser did not exercise live production authentication, actual road inventory, genuine OSM-provider response, map tiles, a live AI model inference, engineer login, real assignment scheduling, RHI on a populated road, or a maintenance work-order mutation. The empty local SQLite GIS correctly rendered its empty/disabled states.

## Code and test changes

- `package.json`, `package-lock.json`: added `@playwright/test` and `test:e2e` script.
- `playwright.config.js`: Edge channel, loopback Vite/Flask servers, one worker, isolated per-run output and SQLite DB path.
- `scripts/run_e2e_backend.py`: disposable SQLite backend with fixed local directory fixtures and an explicit SQLite assertion.
- `tests/e2e/phase3c1.spec.js`: real-browser scenario, external request interception, viewport checks, screenshots and browser diagnostics.
- `srams-gis/react/GISMap.jsx`, `srams-gis/react/VectorRoadLayer.jsx`, `src/components/inspections/InspectionLocationPicker.jsx`: allow the map pin picker to receive clicks without interactive road-vector hit testing and disable zoom/fade animations while the modal is open; other GIS maps keep road interaction and animation enabled.
- `backend/app/routes/gis_routes.py`: the no-authorized-region branch of `/gis/summary` now returns all nine zero-valued summary fields expected by the frontend contract.
- `backend/tests/test_gis_api.py`: regression assertion for that empty-jurisdiction summary contract.
- Original copies of `gis_routes.py` and `test_gis_api.py` are at `%TEMP%\srams-test-tmp\phase3c1-prechange\gis_routes.py.original` and `test_gis_api.py.original`. Original copies of the GIS map, vector layer and inspection picker are preserved at `%TEMP%\srams-test-tmp\phase3c1-prechange\map-interaction-fix\`; `package.json` and `package-lock.json` copies are under `%TEMP%\srams-test-tmp\phase3c1-prechange\`.

An early run that closed the picker immediately after a pin update surfaced a Leaflet `_leaflet_pos` page error from an in-flight zoom transition. Animated map changes are now disabled only inside the inspection picker. The final E2E confirms the same click/confirm path with **no added wait** and **zero** uncaught page errors.

## Regression and build checks

| Check | Command | Result |
|---|---|---|
| Full backend suite | `<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q -W ignore::DeprecationWarning -p no:cacheprovider --basetemp %TEMP%\srams-test-tmp\phase3c1\pytest-backend-final-20261211T1237` | Exit 0, **214/214 passed**, isolated test DBs |
| Frontend JS regressions | `node --test srams-gis\tests\contracts.test.mjs srams-gis\tests\core.test.mjs srams-gis\tests\react.test.mjs tests\roadSearch.test.mjs src\__tests__\gisFrontend.test.mjs tests\inspectionLocationPicker.test.mjs` | Exit 0, **34/34 passed** |
| Production bundle | `npm run build -- --outDir %TEMP%\srams-test-tmp\phase3c1-build-final2` | Exit 0, 184 modules, 2.12 s |

The production build still emits the existing CSS minification warning near source line 7332 and a >500 kB JavaScript chunk advisory. These did not fail the build.

## Remaining acceptance limits

- This is local browser verification with a dynamically created SQLite administrator, fixtures and no production credentials. It does not assert Aiven schema/data readiness or production sign-in.
- Actual OSM road discovery and tiles were blocked; the preview item was synthetic.
- Actual YOLO inference was not run in the browser; the report endpoint's failure and success responses were mocked.
- A live assignment was not submitted; no active engineer existed in the disposable fixture. Engineer portal and Android APK remain unverified.
- Populated road detail/RHI and maintenance workflows require GIS records and need a separately authorized live-data run.

**Decision:** Phase 3C.1 local browser acceptance passed for the tested flows. Overall live deployment and Android integration readiness remains **NO-GO / pending** until live-data, engineer, real AI and Android checks are completed under their existing approvals.
