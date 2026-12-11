# SRAMS Phase 3C — E2E Test Report

**Date:** 2026-12-11  
**Result:** Local browser E2E passed. Live-data and Android acceptance remain pending.

## Scope and safety

Playwright 1.66.0 drove Microsoft Edge 158.0.4370.61 against loopback Vite and Flask servers. The backend used a disposable SQLite database under `%TEMP%\srams-test-tmp\phase3c1\`; its runner asserts SQLite and disables migrations. External OSM, font, location-picker, nearest-road, and citizen-report calls were intercepted by fixtures as applicable. No Aiven or local MySQL connection, `.env` access, production write, migration, OSM import, corridor backfill, or Android build occurred.

## Results

| Check | Result |
|---|---|
| Browser E2E | `npm run test:e2e -- --reporter=line` — **1 passed, 0 failed, 0 skipped**, 16.8 seconds |
| Backend regression suite | **214/214 passed**, exit 0, isolated SQLite fixtures |
| Frontend Node tests | **34/34 passed**, exit 0 |
| Production build | `npm run build -- --outDir %TEMP%\srams-test-tmp\phase3c1-build-final2` — exit 0, 184 modules, 2.12 seconds |

The build still reports the existing CSS minification warning near source line 7332 and a large JavaScript chunk advisory; neither failed the build.

## Browser flows exercised

1. Public home page rendered.
2. Invalid administrator login showed an error; a test administrator then logged into the isolated SQLite backend.
3. Admin dashboard rendered and retained its session after reload; logout completed.
4. Dashboard and GIS layouts were checked at 1440×900, 768×1024, and 390×844 with no horizontal overflow.
5. Inspection schedule required-field validation worked. A mocked dashed OSM preview rendered; a real map click reached the intercepted jurisdiction validation (HTTP 200), then the mocked nearest-road response produced an explicit unmatched manual pin with blank road and segment IDs. No assignment was submitted.
6. GIS summary, coverage, and MVT calls ran against the isolated backend; the empty-jurisdiction summary returned its expected zero-value contract.
7. Citizen image validation displayed correctly. The report endpoint was mocked for failure and success responses; no report was persisted.

## Browser diagnostics and artifacts

- Uncaught page errors: **0**.
- Console error-level messages: **11**, expected from unauthenticated/invalid-login 401s and the deliberately mocked 503 response.
- App API responses counted as errors: **10 × 401** auth checks and **1 × 503** fixture.
- Failed requests: **17**, all `net::ERR_ABORTED` during navigation or component unmount.
- External requests intercepted: **77** OSM-tile/font requests; none were forwarded externally.
- Screenshots and `browser-issues.json`: `%TEMP%\srams-test-tmp\phase3c1-artifacts\run-2026-12-11T07-19-05.060Z\` (11 PNGs).

An earlier browser attempt at 06:54 timed out waiting for inspection-location validation. Another early picker run exposed a Leaflet `_leaflet_pos` error while closing during an animated zoom. The final run passed the map-click and immediate-confirm flow after picker interaction and animation corrections.

## Source corrections recorded for this verification

- The inspection location picker disables road-vector hit testing while selecting a point and disables map animations inside the picker, so map clicks reach the pin flow and modal teardown does not race Leaflet animation.
- The no-authorized-region `/api/v1/gis/summary` branch now returns all nine zero-valued fields expected by the frontend; a backend regression test covers the contract.
- E2E configuration and test files use a disposable SQLite backend, intercept external/test APIs, capture responsive screenshots, and collect browser diagnostics. Detailed file inventory is in `PHASE3C1_BROWSER_VERIFICATION_REPORT.md`.

## Limits and decision

This run used local fixtures and an empty SQLite GIS. It did not validate production authentication, live Aiven schema/data, real OSM search or tiles, real YOLO inference in the browser, engineer login, populated-road RHI, maintenance workflows, assignment submission, or Android. **Local browser acceptance passed for the listed flows; overall live deployment and Android sign-off remain pending.**
