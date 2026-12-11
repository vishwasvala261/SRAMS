# SRAMS Phase 3C — Frontend Audit Report

**Date:** 2026-12-11  
**Active project:** `<EDI_1>\SRAMS-main-final\SRAMS-main`  
**Status at original Phase 3C audit:** Source/API audit and targeted corrections completed. At that time, browser verification was blocked. See §9: Phase 3C.1 has since completed an isolated Edge browser run; production and live-data workflows remain unverified.

## 1. Executive Summary

The existing React/Vite application uses a custom history router, separate administration/engineer auth contexts, service modules for API calls, and shared Leaflet GIS components. The browser administration flow uses HTTP-only cookie sessions and in-memory CSRF tokens; it does not use the department Bearer login as its browser login. Route and payload inspection found that the main admin, assignment, inspection, GIS, notification and maintenance requests correspond to Flask routes.

Two concrete issues were corrected:

1. A frontend location-picker test still expected the obsolete `/api/v1/gis/osm/roads/search` URL. The backend and component use `/api/v1/osm/roads/search`; the test now locks that actual route.
2. The admin dashboard mapped missing/`unassessed` priority to `low`. It now keeps that state neutral (`Unassessed`) and excludes it from the four assessed-priority counts.

Frontend Node tests pass **34/34**, isolated authentication/assignment/inspection backend tests pass **39/39**, and Vite builds successfully (184 modules). A Vite dev-server HTTP smoke check returned 200 for `/`, `/src/main.jsx`, and `/src/App.jsx`.

No authorized Administrator credentials were available. The project has no Playwright/Cypress configuration or browser test script. The desktop browser helper failed twice before returning a browser/window inventory, so no actual browser-rendered page, console, network panel, responsive viewport, screenshot or authenticated workflow was verified. No live login, OSM discovery, production mutation or AI upload was attempted. Based on these limits, the frontend is **not yet ready for Android integration sign-off**.

## 2. Frontend Architecture and Component Inventory

### Entry and routing

- Entry: `src/main.jsx` mounts `src/App.jsx` and global Bootstrap/SRAMS CSS.
- `src/App.jsx` composes `ThemeProvider`, `RouterProvider`, `AuthProvider` and `EngineerAuthProvider`.
- `src/router.jsx` implements path matching and history navigation directly. It is not React Router.
- `ProtectedAdminRoute` and `ProtectedEngineerRoute` call their respective session `/me` verifier before rendering protected pages.
- There is no application-level React error boundary (`ErrorBoundary`/`componentDidCatch`) in `src`.

### Major pages and shared UI

| Area | Frontend components |
|---|---|
| Public/entry | `HomePage`, `Navbar`, `RoleSection` |
| Admin account | `DepartmentRegistration`, `AdminLogin`, `AdminPortal`, `ProtectedAdminRoute` |
| Admin operations | `AdminDashboard`, `DashboardSidebar`, `DashboardHeader`, `DashboardMapWorkspace`, `RoadSummaryCards`, `RepairPriorityPanel`, `RoadDetailDrawer` |
| Admin inspections | `AdminInspections`, `AdminInspectionDetail`, `AdminScheduleInspection`, `InspectionLocationPicker`, `InspectionDetailReport` |
| Admin engineers | `EngineerManagement`, `AddEngineerForm`, `EngineerListTable`, `EngineerCreationSuccess` |
| GIS | `NationalGISPage`, `GISMap`, `GISBaseLayer`, `VectorRoadLayer`, `RoadSegmentLayer`, `MapControls`, `RoadFilters`, coverage/condition/error/loading components |
| Shared GIS evidence | `RoadInspectionPanel`, `ReportHistoryPanel`, `RoadAssessmentHistory` from `srams-gis/react` |
| Engineer application | `EngineerLogin`, dashboard/profile/notifications/inspection wizard and shared `SramsGisWorkspace` pages |
| State/API | `AuthContext`, `EngineerAuthContext`, `ThemeContext`, services in `src/services`, shared contracts/client in `srams-gis/core` |

No component was removed as unused. Engineer placeholder/secondary pages are outside the municipal admin audit; they were not treated as production functionality without inspecting their dedicated workflows.

## 3. Frontend to Backend API Map

Routes below were checked against the Flask route decorators in `backend/app/routes`. Methods shown are the methods used by the frontend.

| Feature | Frontend entry | Backend contract | Status / evidence |
|---|---|---|---|
| Admin browser authentication | `AdminLogin`, `AuthContext`, `authService.js` | `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout` | Request maps to `department_id`, `administration_id`, `password`; service includes cookies, keeps CSRF token in module memory, and clears password on failed login. Live success is blocked by missing authorized account. |
| Engineer browser authentication | `EngineerLogin`, `EngineerAuthContext`, `engineerAuthService.js` | `POST/GET /api/engineer/auth/login|me`, `POST /api/engineer/auth/logout` | Separate cookie session and CSRF token state. The shared GIS SDK also has a Bearer-token client; that is a separate integration and is not evidence of the browser login contract. |
| Admin portal/dashboard | `AdminPortal`, `AdminDashboard` | `GET /api/v1/gis/principal`, `/api/v1/gis/summary`, `/api/v1/gis/coverage`, `/api/v1/gis/maintenance`, `/api/v1/gis/reports`; `GET /api/admin/engineers`, `/api/admin/notifications` | Source uses the returned `data.gis_context`, summary/coverage structures and item lists. Live summary and empty road API behavior were verified in Phase 3A; no authenticated admin dashboard session was available. |
| Managed roads and map | `AdminDashboard`, GIS client/components | `GET /api/v1/roads`, `/api/v1/roads/<road_id>`, `/api/v1/roads/<road_id>/segments`, `/api/v1/road-segments`, `/api/v1/road-segments/search`, `/api/v1/road-segments/<segment_id>`, GIS MVT/coverage routes | Methods and paths match the Flask routes. Zero live roads means segment selection, details and real road geometry cannot be exercised against Aiven. |
| Inspection location | `InspectionLocationPicker`, `assignmentService.js` | `GET /api/v1/inspection-locations/search`, `POST /api/v1/inspection-locations/validate`, `GET /api/v1/road-segments/nearest`, `GET /api/admin/roads/lookup` | Search/validation/nearest/pin are separate requests. Pin validation precedes nearest-road matching. OSM preview calls the protected `GET /api/v1/osm/roads/search`; the stale test was fixed. |
| Admin assignments | `AdminScheduleInspection`, `AdminInspections` | `POST/GET /api/admin/inspections/assignments`, `GET/PATCH /api/admin/inspections/assignments/<id>` | Frontend sends nullable `road_id` for confirmed unmatched manual pins and location metadata; it handles backend field errors. API behavior is covered by isolated SQLite tests, not a production write. |
| Admin submitted inspections | `AdminInspections`, `AdminInspectionDetail` | `GET /api/admin/inspections`, `/api/admin/inspections/<id>`, protected photo route | Source uses admin list/detail/read paths. Existing live records were not opened in an authenticated UI. |
| AI damage results | Shared `CitizenReportForm`, `ReportHistoryPanel`, admin dashboard report/segment panels | `POST /api/v1/reports` (multipart report, backend may run AI); protected `POST /api/v1/ai/detect-damage`; report/segment reads return `ai_detections` | The admin dashboard displays linked report/detection evidence through shared panels. No separate admin-only inference page was found. The dedicated inference endpoint is not invoked by the reviewed admin dashboard. Live upload was not attempted. |
| RHI / priority | `RoadInspectionPanel`, dashboard priority cards/table | `GET /api/v1/road-segments/<segment_id>` returns `rhi`; summary/search/maintenance routes supply priorities | UI renders nullable RHI as “Unassessed”, per-segment grade/factors and a separate priority score. No corridor-level RHI route/UI was found. Live road-detail RHI is blocked by zero segments. |
| Maintenance | `AdminDashboard`, `RoadInspectionPanel`, shared `SramsGisWorkspace` | `GET /api/v1/gis/maintenance`, `PATCH /api/v1/road-segments/<segment_id>/maintenance`, `GET /api/v1/maintenance/<action_id>/evidence` | Queue and update routes exist; admin is described/limited to scheduling, while engineer condition verification is separately gated. No production update was sent. |
| Notifications | `NotificationDropdown`, `notificationService.js` | `GET/PATCH /api/admin/notifications...` | Route family and CSRF/cookie handling match; authenticated state not live-tested. |
| Engineer administration | `EngineerManagement`, `engineerService.js` | `GET/POST /api/admin/engineers` | Uses cookie session and in-memory admin CSRF. Account creation was not tested against production. |

No other concrete path/method mismatch was found in the inspected admin request paths. This is a source contract audit, not proof every route returns correctly under a live authenticated session.

## 4. Authentication and Session Findings

- Administration browser login POSTs the expected three snake-case fields. Successful response requires `authenticated` and `user`; the server session is carried in an HTTP-only cookie and the CSRF token is kept in JavaScript module memory.
- Admin and engineer service fetches set `credentials: 'include'`. Mutating clients attach `X-CSRF-Token` where their session service supplies one.
- Passwords are sent in request bodies only; browser service code does not put them in local/session storage. Admin and engineer browser session/user objects live in React state. The separate shared Bearer GIS client remains a distinct optional client surface.
- Both auth providers call `/me` at provider initialization and protected-route entry, supporting refresh/session revalidation. There is no explicit client timer for session expiration. A later 401 is converted by individual service clients to an error; a universal route-level 401 event/redirect is not evident in the admin context.
- The auth fetch helpers treat any non-2xx or fetch failure from `/me` as no verified user. Protected pages therefore fail closed and redirect to login; the UI does not distinguish an expired session from a temporary API outage.
- Logout sends the CSRF header when available and clears the in-memory token. Successful live login, refresh, expiry, logout invalidation, and role rejection were not tested in a real browser. Phase 3A records protected live endpoints returning 401 without credentials; that verifies the unauthenticated boundary only.
- Isolated backend tests include auth and role workflows; the focused run for this phase passed 39/39 SQLite test cases.

## 5. Dashboard, GIS, Inspection and Operational Findings

### Dashboard / empty data

The admin portal links to `/admin/dashboard`. The dashboard requests GIS context and telemetry, maps returned summaries into cards, shows a priority empty state when there are no records, and renders a map workspace/coverage notice. Its source does not hardcode road counts. The live Aiven baseline is 0 road segments and 0 corridors, so populated roads, road details and map selection cannot be verified live. Phase 3A previously verified read-only GIS endpoints and empty road responses.

Corrected a data presentation defect: an `unassessed` or absent priority used to become `low` in the dashboard table. `normalizeDashboardPriority()` now preserves `Unassessed` and unknown states; only the four recognized priorities contribute to the four assessed-priority counts. The unit regression test covers null, unassessed, critical, medium, low and an unrecognized state.

### GIS map and OSM

The Leaflet-based map has existing base/vector/segment layers and coverage states. Temporary OSM previews use a dashed orange layer and OpenStreetMap attribution; selected previews show OSM identity with blank SRAMS IDs. The preview route is protected and no live OSM provider call was made. No browser map rendering, tile load, map resize, control or layer interaction was observed due browser-tool failure.

### Inspection workflow

Admin list/schedule/detail components map to the assignment and inspection routes. The location picker keeps area search, candidate preview, point selection, jurisdiction validation, nearest-road matching and manual-pin confirmation distinct. Migration 017 data fields are preserved in the UI/API contract described in Phase 3A; current focused isolated backend tests cover assignment and inspection paths. No live assignment/inspection was changed.

### AI, RHI and maintenance

- AI detections are submitted as part of the shared citizen-report workflow and surfaced through report history; admin review is evidence display rather than a separate inference interface. A model prediction remains separate from engineer verification. No UI image upload/inference was run in this phase.
- RHI is returned by the segment-detail API and rendered per segment. Null score is labeled “Unassessed”; evidence factors and priority score are separate. No corridor roll-up is implemented or displayed. Live UI validation is blocked by no road segments.
- Maintenance queue and work-order controls exist. Admin maintenance scheduling and engineer field verification are differentiated in the shared panel. Mutating controls were inspected but never submitted against Aiven.

## 6. UI/UX, Responsive Behavior and Errors

- `src/index.css` and `src/styles/adminDashboard.css` contain responsive breakpoints including 1024/768/680px and admin breakpoints around 1100/900/768/576px. Mobile sidebar/menu styles and form/wizard layout rules exist.
- Login, forms, tables, map workspace, loading states, inline alerts and empty states are present in source. Several use `role="alert"`, `role="status"` and `aria-live` for messages.
- No visual viewport testing was completed. Desktop/tablet/mobile usability remains **source-inspected, not visually verified**.
- There is no app-level error boundary. Individual pages/components handle many API errors and display route-specific messages; a render-time uncaught React exception may still terminate the affected tree.
- No browser console or network panel was available; no console-error/failed-request count can be reported.

## 7. Corrections and Preservation

Changed application/test files:

- `src/pages/admin/AdminDashboard.jsx` — stop converting absent/unassessed priority to low.
- `src/components/admin/dashboard/priorityConfig.js` — add neutral dashboard priority normalization.
- `src/__tests__/gisFrontend.test.mjs` — cover unassessed/unknown priority handling.
- `tests/inspectionLocationPicker.test.mjs` — replace stale old OSM route assertion with the verified backend URL.

Exact original copies of all four files were SHA-256 verified under `%TEMP%\srams-test-tmp\phase3c-prechange\` before edits. No backend source, migration, environment file, lockfile, dist output or project configuration was changed. The build output is under `%TEMP%\srams-test-tmp\phase3c-dist`.

## 8. Remaining Defects and Blockers

1. No authorized Administrator credentials were available; production login, authenticated dashboard, assignment and protected map interactions remain unverified.
2. Aiven has no road segments/corridors; segment detail, road selection, live RHI and active maintenance-on-road flows cannot be demonstrated.
3. Browser automation is not configured. The desktop browser helper failed twice with `failed to write kernel assets: The system cannot find the path specified (os error 3)` before returning app/window inventory. No UI screenshot, console log or browser network trace was collected.
4. Session-expiry UI cannot differentiate a temporary `/me` service failure from an expired session and does not use an explicit expiry timer.
5. No global React error boundary is present.
6. There is no dedicated Admin AI inference UI; admin reads detections associated with reports/segments. Whether that is sufficient product behavior should be decided before claiming an admin inference workflow.
7. Mobile/tablet layout is only supported by CSS source evidence; visual checks are pending.
8. Vite continues to warn about CSS minification near source line 7332 and a JavaScript chunk above 500 kB. Build succeeds.

At the original audit point, no further source changes were recommended without a browser-backed repro or product decision. Phase 3C.1 produced browser repros, and the resulting targeted fixes are listed in §9.

## 9. Phase 3C.1 Addendum — Real Edge Browser Verification (2026-12-11)

This addendum supersedes the original report's statements that browser automation and responsive visual checks were unavailable. The original source audit remains a historical record; this section records the later isolated browser-backed verification.

- Playwright 1.66.0 drove installed Microsoft Edge 158.0.4370.61 against the real Vite/Flask app on loopback. The backend used a uniquely named disposable SQLite file under `%TEMP%\srams-test-tmp\phase3c1\`; `scripts/run_e2e_backend.py` verifies the database URL is SQLite, sets migrations off, and creates schema only in that disposable test database.
- The final browser test passed **1/1** in **16.8 s**. It rendered the public page; exercised invalid and valid local administrator login, dashboard session reload and logout; checked dashboard and GIS at 1440×900, 768×1024 and 390×844 with no horizontal overflow; tested the inspection form's required-field errors; rendered a mocked dashed OSM preview; clicked the map and received HTTP 200 from the location-validation fixture; confirmed an `UNMATCHED` manual pin with NULL road/segment IDs; and exercised citizen photo validation plus mocked report-failure/success display.
- The location-picker browser repro showed that road-tile interaction intercepted map input. `GISMap`/`VectorRoadLayer` now accept an `interactiveRoads` option; the inspection picker disables road-layer interaction while it is in point-picking mode and disables its zoom/fade animations so closing after a pin cannot race Leaflet's transition teardown. Normal GIS maps retain road interaction and animation. A separate source correction makes the no-jurisdiction `/api/v1/gis/summary` response use the same nine-field contract as the normal summary; `backend/tests/test_gis_api.py` now asserts it.
- Browser evidence: **0 uncaught page errors**. An early accelerated close exposed a Leaflet `_leaflet_pos` error from unmounting during an animated zoom; the final browser run passed the same immediate confirm path after picker-only animation was disabled. The 11 console error-level messages were expected test responses: unauthenticated/invalid-auth 401s and one deliberately mocked citizen-report 503. The 17 `ERR_ABORTED` requests happened during navigation/unmount; 77 external font/OSM tile requests were intercepted and fulfilled locally. No external tile or OSM-provider request was sent.
- Supporting regression checks passed: backend pytest **214/214** (exit 0, isolated fixtures), frontend Node tests **34/34**, and production build **184 modules** (exit 0). The build retains the existing CSS minifier warning near source line 7332 and the large-bundle advisory.
- Screenshots and browser log are stored outside the project in `%TEMP%\srams-test-tmp\phase3c1-artifacts\run-2026-12-11T07-19-05.060Z\`.

- A pre-final browser attempt at 06:54 timed out waiting for the inspection-location validation response. The final run passed that map-click/validation flow after the picker interaction corrections; the final result above supersedes the earlier attempt.

This was an isolated UI/API run, not production acceptance. The OSM search/preview and nearest-road result were fixtures; the basemap tiles were blocked. The department, session and login were created only in disposable SQLite. The inspection assignment submit button was not used, the citizen report endpoint was intercepted (no report persisted), and no real YOLO inference, live road/RHI/work-order state, engineer browser session or Android build was exercised. Aiven/local MySQL, `.env`, migrations, OSM imports and corridor backfills were untouched. **Browser verification is complete for the listed local flows; full live-data/Android sign-off remains pending.**
