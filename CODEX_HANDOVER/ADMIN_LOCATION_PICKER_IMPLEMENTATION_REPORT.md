# Admin Inspection Location Picker Implementation Report

Date: 2026-12-11

## Result

Implemented a dynamic, jurisdiction-scoped location picker integrated into the existing Administrator → Assign Inspection form. No database connection, migration, backfill, `.env` change, or live data write was performed.

## Source audit

The existing page is `src/pages/admin/AdminScheduleInspection.jsx`. The road ID input and its existing lookup remain in place; the Map button is in the same input row. The existing Leaflet-based picker and authenticated road-nearest API were reused. Before this change, the picker supported road search and map pins but not independent area search or a distinct exact-pin jurisdiction validation endpoint. See [ADMIN_LOCATION_PICKER_SOURCE_AUDIT.md](ADMIN_LOCATION_PICKER_SOURCE_AUDIT.md).

## Changed and added files

- `backend/app/gis/place_search_service.py` — SRAMS-first place search and optional server-side Nominatim fallback.
- `backend/app/gis/inspection_location.py` — validates a manual pin and any supplied SRAMS region against verified authorized geometry.
- `backend/app/routes/gis_routes.py` — authenticated search and exact-pin validation endpoints; nearest-road response handles unavailable road data explicitly.
- `backend/app/config.py` — place-search URL, contact and timeout configuration.
- `backend/tests/test_admin_location_picker.py` — isolated backend coverage for scoped search, pin validation and provider filtering.
- `src/services/assignmentService.js` — picker API calls using existing credentials/CSRF conventions.
- `src/components/inspections/InspectionLocationPicker.jsx` — independent area search, map navigation, pin placement, exact validation, road matching, and explicit confirmation/cancel.
- `src/pages/admin/AdminScheduleInspection.jsx` — adjacent Map button and return to the original assignment form/submission flow.
- `srams-gis/react/RoadSegmentLayer.jsx`, `src/styles/adminDashboard.css` — boundary status rendering and picker styling.
- `tests/inspectionLocationPicker.test.mjs` — focused frontend behavior checks.

## API and data behavior

- `GET /api/v1/inspection-locations/search?q=...` requires an authenticated administration principal. It searches actual `AdminRegion` rows and includes their polygons only when SRAMS marks the geometry verified. Candidates must be wholly covered by the principal department's authorized geometry.
- When no SRAMS search result exists, the backend can query Nominatim for the submitted query (no autocomplete). It bounds provider search to the authorized scope and filters returned center points against that geometry. Provider outlines are marked `provider_unverified`; they are navigational context, never jurisdiction proof. OSM attribution is displayed.
- `POST /api/v1/inspection-locations/validate` checks the exact selected coordinates on the backend against the authenticated department's active, verified scope. A submitted region ID is rechecked against the point and authorized region; a client-provided ID is not trusted.
- `GET /api/v1/road-segments/nearest` remains responsible for road matching. A road match requires actual road/segment identifiers. An unmatched pin keeps both IDs null and requires explicit manual-pin confirmation. Jurisdiction validation and road matching remain distinct.
- Only explicit confirmation returns the pending selection to the parent form. Cancel leaves parent state untouched. Assignment submission uses the pre-existing assignment API, whose service revalidates submitted location data.
- Place names, coordinates and boundaries are not hardcoded. Exact locality availability depends on data actually present in `AdminRegion` or provider results.

## Security, provider and database constraints

The historical Aiven inventory described only state/district/municipal polygons and no locality rows; it was not rechecked for this implementation. Search results for specific Pune neighborhoods therefore cannot be claimed until present-day data or provider responses are verified. No locality geometry is fabricated.

The Nominatim adapter uses a descriptive User-Agent, optional `GIS_PLACE_SEARCH_CONTACT`, explicit user-submitted queries, an in-process 1 request/second throttle, and a bounded in-memory cache. The throttle is process-local; a multi-worker deployment needs a shared limiter or a provider arrangement that enforces the public service policy globally. Provider requests were mocked in automated tests; no live geocoding query was sent. See the [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/).

The current models/services contain fields for the assigned target, but the live database schema was not inspected. Historical handover notes identify migrations 016/017 as pending for full manual-pin assignment persistence. Since migrations are prohibited for this work, live persistence and end-to-end operation against Aiven remain unverified. No database readiness claim is made.

## Verification

- Focused picker frontend tests: 3 passed.
- Frontend regression suite: 32 passed.
- Production build: passed; Vite emitted the existing CSS syntax warning near generated CSS line 7332 and a large JavaScript chunk warning.
- Backend full suite: passed; all 179 collected tests reached 100% with exit code 0 using isolated SQLite fixtures and `TEST_DATABASE_URL` cleared.
- No live browser E2E, external geocoder, MySQL/Aiven, or Android APK verification was performed.

## Remaining limitations

1. Exact locality search requires corresponding SRAMS region rows or a successful provider result; historic Aiven coverage is not enough to promise neighborhood results.
2. Multi-worker deployments must provide a shared external-provider rate limit before enabling public Nominatim fallback at scale.
3. Assignment schema compatibility and durable persistence of confirmed pins on Aiven need a fresh read-only schema audit. Do not apply migrations 016/017 without separate approval.
4. Tests cover the new service/routes and basic frontend integration; the full acceptance list's real-browser and live-DB cases remain unverified.

## Approval boundary

No additional approval was needed for the source changes and isolated tests. Aiven writes, DDL/migrations, imports/backfills, environment edits, or changes to external MySQL configuration remain outside this implementation and require the existing explicit authorization boundary.
