This prompt instructs Codex to **resolve the hosted OSM API timeout problem without rewriting the existing implementation**, verify real road geometries, and preserve the existing assignment workflow. It does not touch Aiven.

# SRAMS — Resolve Hosted OSM Road API and Complete Live Verification

## Objective

Continue the existing India-wide OSM road discovery implementation in:

`<EDI_1>\SRAMS-main-final\SRAMS-main`

The implementation report is:

`CODEX_HANDOVER/INDIA_WIDE_OSM_API_IMPLEMENTATION_REPORT.md`

The implementation currently supports bounded road previews through the existing Flask backend and React/Leaflet inspection location picker.

Automated tests and frontend build passed, but live public Overpass road-feature requests timed out.

**Your task is to resolve the provider problem, establish reliable hosted road geometry retrieval, and verify the complete existing workflow. Do not restart the implementation.**

---

## 1. Preserve and audit existing work

Before modifying anything:

1. Inspect the current repository state and determine whether Git is available.
2. Review all changes made for the OSM API implementation.
3. Read the existing implementation report.
4. Inspect:
   - `backend/app/gis/osm_road_discovery.py`
   - `backend/app/routes/gis_routes.py`
   - `backend/app/config.py`
   - `backend/tests/test_osm_road_discovery.py`
   - `srams-gis/react/GISMap.jsx`
   - `src/components/inspections/InspectionLocationPicker.jsx`
   - `src/services/assignmentService.js`
   - `tests/inspectionLocationPicker.test.mjs`
5. Inspect existing environment-variable names and provider configuration without printing secret values.
6. Preserve all current changes and pre-change snapshots.

Do not use destructive Git commands, overwrite backups, or recreate already implemented functionality.

---

## 2. Resolve the hosted road-feature provider problem

Current provider behaviour:

- Geocoding uses public Nominatim by default.
- Road feature retrieval uses public Overpass by default.
- Live Overpass requests timed out for Pune, Mumbai, Nagpur, NH 48 and MG Road.
- No successful road geometry response was demonstrated.
- No commercial provider key was confirmed in the existing configuration.

Investigate hosted OSM-derived road-data services that can provide actual road geometries.

Evaluate suitable options such as:

- A properly provisioned Overpass-compatible hosted service.
- Geoapify or another hosted OSM-derived feature API.
- LocationIQ or another suitable road/feature retrieval service.
- Existing configured providers if they support actual road feature retrieval.

Do not assume every geocoding provider provides road geometries. Verify API capabilities from authoritative provider documentation.

For each candidate, determine:

- Whether it supports India-wide coverage.
- Whether it returns actual road geometries.
- Whether it supports road-name and highway-reference searches.
- Whether it supports bounding-box/viewport queries.
- Authentication requirements.
- Usage limits and relevant commercial restrictions.
- Attribution and OSM licensing obligations.
- Whether its terms support the expected SRAMS use.

Do not invent API endpoints, query formats, credentials or provider capabilities.

Prefer one primary production-suitable provider with a fallback only when that fallback is permitted and useful.

If an API key is required:

- Identify the exact provider and required configuration variable.
- Tell the user which key must be obtained and where it belongs.
- Never request the key in chat.
- Never print or expose its value.
- Do not claim live verification without an actual authenticated request.

If no provider can be used without user credentials, complete all safe code preparation and clearly report the exact credential requirement. Do not pretend the live integration works.

---

## 3. Improve the existing provider abstraction

Extend `osm_road_discovery.py` rather than creating a competing implementation.

Required behaviour:

### Search

- Indian city and locality search.
- Road-name search.
- Highway-number/reference search, such as NH 48.
- Landmark-based road discovery.
- Bounded map viewport road queries.

### Geometry

- Retrieve actual road LineString/MultiLineString geometries.
- Validate coordinate order, coordinate ranges and geometry structure.
- Reject malformed, empty or invalid features.
- Ensure geometries are suitable for Leaflet rendering.
- Preserve relevant OSM metadata.

### Identity

Keep these separate:

- External OSM way/relation ID.
- SRAMS road ID.
- SRAMS segment ID.

Temporary external features must have null SRAMS IDs until explicitly matched or selected through the existing SRAMS workflow.

### Reliability

Implement:

- Provider timeouts.
- Bounded retries for transient failures.
- Bounded query areas and result counts.
- Response-size limits.
- Cache.
- Rate limiting consistent with provider terms.
- Clear errors for authentication, rate limits, timeout, invalid response and unavailable service.
- No fabricated fallback features.

The current process-local cache and throttle are not sufficient as a production distributed deployment. Document the remaining infrastructure requirement or implement a shared mechanism only if the existing project already has a suitable dependency.

Do not use unrestricted nationwide Overpass queries.

---

## 4. Preserve the current frontend and assignment workflow

Integrate the improved provider with the existing React/Leaflet implementation.

The expected workflow:

1. User submits a road or location search.
2. Backend retrieves road features.
3. Map navigates to the relevant location.
4. Temporary road geometries appear on the map.
5. User selects a road.
6. UI displays available OSM metadata.
7. User continues through the existing explicit assignment confirmation workflow.
8. Existing jurisdiction validation and nearest SRAMS segment matching remain authoritative.
9. Manual pin placement remains available if no road feature is found.

Important:

- Searching must not create database road records.
- Do not automatically persist external OSM features.
- Do not pass OSM IDs into SRAMS road-ID or segment-ID fields.
- A discovered road outside an administrator's verified jurisdiction must not become assignable.
- Provider failure must not break manual pin placement.
- Preserve the existing administrator and engineer workflows.

Do not redesign the GIS interface.

---

## 5. Live API verification — mandatory

Use actual hosted provider requests. These must be read-only.

Test all six cases:

1. Pune road search.
2. Mumbai road search.
3. Nagpur road search.
4. NH 48 road-reference search.
5. MG Road search in Mumbai.
6. Pune viewport bounding-box geometry retrieval.

For each case record:

- Provider name.
- Request mode.
- HTTP status.
- Response time.
- Number of features returned.
- Geometry types.
- Geometry validation result.
- Whether the returned geometry can be rendered on the existing Leaflet map.

At least one returned road geometry from each successful location test must be inspected and validated.

Do not count geocoding success as road discovery success.

Do not count a successful empty response as proof of useful road coverage.

If a provider fails:

- Capture the actual error.
- Determine whether it is a credential, rate-limit, policy, connectivity or query problem.
- Correct the underlying issue where possible.
- Do not switch providers silently.
- Do not fabricate test results.

---

## 6. Automated and frontend verification

Run relevant tests for:

- Provider response parsing.
- Road geometry validation.
- Search ranking.
- Bounding-box limits.
- Provider failures.
- Timeout and retry behaviour.
- Cache and throttling.
- OSM/SRAMs ID separation.
- Jurisdiction enforcement.
- Manual pin fallback.
- Picker integration.

Run the existing frontend build.

If browser E2E tooling is available, test:

- Search.
- Map navigation.
- Road overlay.
- Road selection.
- Assignment confirmation.
- Manual pin fallback.

Do not claim browser E2E success if only unit tests were run.

The previous reported baseline was:

- Backend focused tests: 12 passed.
- Inspection picker tests: 3 passed.
- GIS React tests: 2 passed.
- Frontend build: passed.

Do not rerun unrelated test suites without a reason.

---

## 7. Database and project safety boundaries

For this task:

- Do not connect to Aiven.
- Do not connect to local MySQL.
- Do not run SQL.
- Do not run migrations.
- Do not call `create_all()`.
- Do not run schema bootstrap.
- Do not import OSM data.
- Do not backfill corridors or road segments.
- Do not download the India PBF.
- Do not import the PMC dataset.
- Do not create nationwide SRAMS road records.
- Do not modify Aiven configuration or credentials.

Keep:\
`SRAMS_AUTO_SCHEMA_BOOTSTRAP=0`

Keep:\
`DB_MIGRATION_ENABLED=false`

Only the existing API-backed preview functionality is in scope.

---

## 8. Completion criteria

The task can be marked complete only if:

1. A suitable hosted OSM-derived road feature provider is configured.
2. Actual road geometries are successfully retrieved.
3. Pune, Mumbai and Nagpur searches work.
4. NH 48 and MG Road searches work.
5. Viewport road geometry retrieval works.
6. Returned geometries validate and render in the existing Leaflet map.
7. OSM IDs and SRAMS IDs remain separate.
8. Existing jurisdiction validation, assignment confirmation and manual-pin fallback work.
9. Automated tests pass.
10. Live test evidence is recorded.
11. Any provider subscription, rate limit or production scaling dependency is documented.

If a required API credential is unavailable, report the implementation as prepared but blocked on credentials. Do not mark it production-ready.

---

## 9. Final deliverable

Update:

`CODEX_HANDOVER/INDIA_WIDE_OSM_API_IMPLEMENTATION_REPORT.md`

Include:

- Provider comparison and documented capabilities.
- Final provider decision and rationale.
- Configuration variable names, never secret values.
- Files changed.
- API route and request/response examples with synthetic examples clearly labelled.
- Road geometry and metadata behaviour.
- Error handling and rate-limit strategy.
- Automated test results.
- Six live API test results.
- Browser E2E evidence, if available.
- Exact remaining production blockers.
- Confirmation that no database connection or changes occurred.

Also provide a concise final summary separating:

- Implemented.
- Automated-test verified.
- Live API verified.
- Browser verified.
- Blocked or pending.

Do not claim nationwide road discovery works until actual live road geometry retrieval has been demonstrated.

**The goal is a genuinely working hosted API road-discovery integration, not merely a successful frontend build.**

**Important:** This prompt deliberately does not authorize Aiven access. Once the API report shows successful live geometry retrieval, we return to the backup and then resolve the duplicate foreign key and migration 015 issue before migrations 014–017.
# Provider Timeout Follow-Up (2026-12-11)

## Finding

The existing bounded discovery implementation remains intact. A fresh configuration check found the default public geocoder and Overpass URLs configured by code, while `GEOAPIFY_API_KEY` and `LOCATIONIQ_TOKEN` are unset in the process environment (only set/unset status inspected; no secret values printed). Public Overpass road-feature calls timed out in the previous live checks. This environment does not establish whether the cause is local network egress/filtering or public endpoint load. No silent mirror/provider substitution was made.

## Provider comparison

| Candidate | Documented capability | Assessment |
| --- | --- | --- |
| Public Overpass API | Overpass QL can return OSM road ways with geometry/tags; public servers publish usage guidance and are capacity limited. | Existing dev fallback; currently times out here and is not a production reliability guarantee. [Overpass usage guidance](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html) |
| Geoapify Places API | API-key authenticated GeoJSON query for categorized places/amenities and spatial filters. | Does not document arbitrary road-network feature search by road name/ref and viewport; not sufficient by itself. [Places API](https://apidocs.geoapify.com/docs/places/places/) |
| Geoapify Routing API | API-key authenticated route calculation returning LineString/MultiLineString road route geometry and optional route details. | Returns paths between supplied waypoints, not a viewport road feature dataset or arbitrary named-road feature query. Not a substitute. [Routing API](https://apidocs.geoapify.com/docs/routing/) |
| LocationIQ | Official docs cover directions, map matching, and nearest-road snapping. | These operate on supplied coordinates/tracks; reviewed docs do not establish general road-feature retrieval by name/ref or viewport. Not sufficient. [LocationIQ Routing API](https://docs.locationiq.com/docs/routing-api) |

No currently configured authenticated provider has documented, verified support for the required arbitrary OSM road features. A provider credential must not be requested until its API contract confirms name/reference and bbox feature geometry retrieval, India coverage, applicable quotas, commercial terms, attribution, and storage/display restrictions. If Geoapify is selected for its documented APIs, its standard Places/Routing APIs alone do not satisfy this requirement. Do not send keys through chat; the user must configure the exact provider key locally after selection.

## Live verification status

The prior live attempts for Pune, Mumbai, Nagpur, NH 48, and MG Road reached the road-feature request but timed out; they yielded no verified road geometries. The Pune viewport geometry request is also not verified. Geocoder resolution is not road-feature success. The six requested live cases remain failed/unverified, and there is no HTTP-success evidence to report for a geometry response. No claims of India-wide live functionality should be made.

## Next blocking requirement

Select and configure a hosted OSM-derived road-feature provider whose official API documentation explicitly supports the required feature query and intended SRAMS use, or make a compliant Overpass endpoint reachable with an approved operational basis. A production multi-worker deployment also needs shared rate limiting/cache or a provider contract sized for expected traffic; current cache and throttle are process-local. Until these conditions are met, keep API discovery as bounded preview functionality and preserve manual-pin fallback.

No Aiven/local MySQL connections, SQL, migrations, schema creation, OSM imports, or backfills were performed during this provider investigation.
