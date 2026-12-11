# SRAMS Phase 3A — Backend Integration Report

**Date:** 2026-12-11  
**Active project:** `<EDI_1>\SRAMS-main-final\SRAMS-main`  
**Execution result:** Backend startup, strict TLS, schema compatibility, safe live APIs, and isolated mutation paths verified. Authenticated live workflows and live-data GIS behavior remain blocked by missing authorized credentials and zero road inventory.

## 1. Executive Summary

The Flask backend started against the configured Aiven MySQL instance with schema bootstrap and migrations disabled. The actual application configuration connected to `srams_db` on the expected Aiven host and port using CA and hostname verification. Read-only GIS endpoints returned successfully, while protected endpoints correctly returned 401 without credentials.

The live schema has 34 tables. The 31 core ORM tables plus the three isolated OSM staging ORM tables account for all 34; table and column-name comparison found no mismatch. Migration 016 location fields, migration 017 actual-GPS/review fields, the active-road uniqueness index, both assignment foreign keys, and SRID 4326 spatial columns were verified. Key operational counts match the pre-run baseline.

The complete backend suite passed **211/211**, including two new disposable-SQLite integration tests for unmatched manual-pin assignment persistence and actual-GPS inspection submission/review. Frontend GIS contract tests passed 29/29, Python syntax parsing passed for 115 files, and the existing YOLO model completed a local inference smoke test.

No application implementation, migration, environment file, or live database schema/data was changed. Two test files were extended to cover previously untested mutation behavior. Phase 3A is **partially blocked**: valid live authentication, admin dashboard access, hosted OSM provider requests, and live road-dependent workflows could not be exercised without authorized credentials and populated road data.

## 2. Environment and Live Aiven Verification

The active external environment file was loaded by `Config.from_env()`. Sanitized configuration values were:

- Host: `mysql-22f1fd88-srams.b.aivencloud.com`
- Port: `28296`
- Database: `srams_db`
- User: `avnadmin`
- CA file: configured, exists, and readable
- `ssl_verify_cert`: enabled
- `ssl_verify_identity`: enabled
- `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0`
- `DB_MIGRATION_ENABLED=false`; migration URL builder returned `None`

The backend was started with `backend/run.py` on `127.0.0.1:5059`. `run.py` checks the bootstrap guard before its startup schema path; the disabled guard skipped bootstrap. The process was stopped after HTTP checks. No local database fallback was used.

Using the database engine created by the Flask application factory, read-only SQL returned:

| Check | Result |
|---|---|
| `DATABASE()` | `srams_db` |
| `VERSION()` | `8.4.13` |
| `CURRENT_USER()` | `avnadmin@%` |
| Server port | `28296` |
| TLS cipher | `TLS_AES_256_GCM_SHA384` (nonempty) |

No password, connection URL, API key, or other secret was printed.

## 3. Architecture and ORM-to-Live-Schema Audit

Reviewed the application factory and startup guard; configuration and SQLAlchemy setup; authentication and authorization; GIS routes and services; road lookup; assignment and inspection services; AI service; RHI; models; migration definitions; and related tests.

- Core application `Base` defines 31 tables.
- OSM staging uses a separate `StagingBase` with three models, matching the intentional isolated staging design.
- Combined model count: 34; live base-table count: 34.
- Missing model tables: none. Unmodeled live tables: none. Column-name mismatches: none.
- SQLAlchemy emitted a reflection warning that it does not recognize MySQL's `geometry` type. Column comparison completed; spatial SRS was checked independently and confirmed as 4326 for `admin_regions.geometry`, `road_corridors.geometry`, and `road_segments.geometry`.
- No source dependency on migration 018 or later was found.

Migration compatibility checks:

- **014:** `osm_ingestion_batches`, `osm_ingestion_cells`, and `osm_staged_ways` exist. Their separate staging models match the live column names.
- **015:** `road_corridors` and the road-segment relationship are present; road and corridor retrieval APIs handled empty inventory.
- **016:** assignment road and location fields exist, including nullable `road_id`, `normalized_road_id`, `road_segment_id`, latitude/longitude, match status/source, and match distance.
- **017:** all seven inspection actual-GPS/review fields exist and are nullable: `actual_latitude`, `actual_longitude`, `actual_gps_accuracy_m`, `actual_location_captured_at`, `actual_location_source`, `assigned_actual_distance_m`, and `actual_location_review_status`.
- The unique `uq_assignments_active_road_key` index remains unique on `active_road_key`; an unmatched assignment stores a null key and does not invent a road identity.
- Both existing assignment foreign keys remain: `fk_inspections_assignment_id` and `inspections_ibfk_1`. Neither was removed or altered.

Final read-only operational counts matched the earlier baseline:

| Table | Rows |
|---|---:|
| `inspection_assignments` | 3 |
| `inspections` | 4 |
| `road_corridors` | 0 |
| `road_segments` | 0 |
| `osm_ingestion_batches` | 0 |
| `osm_ingestion_cells` | 0 |
| `osm_staged_ways` | 0 |

## 4. Live Backend Startup and HTTP Verification

All listed calls were made against the started Flask backend. Successful response bodies were inspected by shape/count only; no personal records were copied into this report.

| Request | Result | Notes |
|---|---:|---|
| `GET /api/locations/health` | 200 | Health route responded. |
| `GET /api/v1/gis/summary` | 200 | Live DB-backed summary structure returned. |
| `GET /api/v1/gis/coverage` | 200 | Coverage structure returned. |
| `GET /api/v1/gis/national-overview` | 200 | National overview structure returned. |
| `GET /api/v1/regions` | 200 | Region list structure returned. |
| `GET /api/v1/road-segments?bbox=...` | 200 | Empty inventory handled. |
| `GET /api/v1/road-segments/search?q=Fergusson` | 200 | Empty inventory/search response handled. |
| `GET /api/v1/roads` | 401 | Admin/staff authorization enforced. |
| `GET /api/v1/gis/reports` | 401 | Authentication enforced. |
| `GET /api/v1/gis/maintenance` | 401 | Authentication enforced. |
| `GET /api/v1/road-segments/nearest?...` | 401 | Staff authorization enforced. |
| `GET /api/v1/gis/principal` | 401 | Authentication enforced. |
| `GET /api/admin/inspections/assignments` | 401 | Admin session required. |
| `GET /api/v1/osm/roads/search?q=Pune` | 401 | Admin authorization stopped the request before provider access. |
| `POST /api/departments/login` with deliberately nonexistent IDs | 401 `INVALID_CREDENTIALS` | Source path performs lookups only for invalid credentials; no account was created or modified. |

Valid login, session/token validation, and admin dashboard reads were not attempted because no authorized test-account credentials were provided. Protected routes returning 401 verifies the access-control boundary, not a successful authenticated workflow.

## 5. Manual-Pin Assignment Workflow

`AdminScheduleInspection.jsx` sends `road_id: null` for a confirmed unmatched pin and includes the pin metadata. The backend validator requires `location_match_status="unmatched"`, `location_source="manual_pin"`, explicit confirmation, valid coordinates, and a verified active region within the department scope. The assignment service stores `road_id`, `normalized_road_id`, and `active_road_key` as null for this case.

Added and passed `test_unmatched_manual_pin_assignment_persists_without_road_ids` using an isolated SQLite fixture. It creates a confirmed manual-pin assignment through the API, checks the serialized response, and reloads the row to verify the null road identifiers and location metadata. No Aiven assignment was created. Matched road assignment behavior is covered by the existing suite; a live match cannot be demonstrated while the live road-segment table is empty.

## 6. Inspection and Actual GPS Workflow

The frontend captures GPS coordinates, accuracy, capture timestamp, and `actual_location_source="gps"`; the submission payload and backend validator use the same field names. The service calculates assigned-versus-actual distance and selects review status using the configured accuracy and discrepancy thresholds. Invalid WGS84 coordinates are rejected.

Added and passed `test_actual_gps_submission_persists_distance_and_review_status` using isolated SQLite. It verifies invalid coordinate rejection, a valid submission, persisted GPS fields, a calculated distance under 100 m, and `WITHIN_THRESHOLD` review status. Live schema types and nullability match the model fields. No live inspection was submitted, and live GPS review remains unverified because production records were not modified.

## 7. OSM Discovery

The effective configuration retained the hosted provider `https://api.overpass.ch/v1`, 12-second discovery timeout, configured external API key, and disabled public-provider fallback. The key was not displayed. Source inspection confirmed the discovery route requires an administration principal and keeps the hosted key server-side.

The live Pune query returned 401 before calling the provider. Mumbai, Nagpur, name/reference, and viewport provider requests were therefore not made. No authentication bypass, public Overpass fallback, nationwide scan, or import was used. The backend regression suite includes OSM discovery and ingestion tests, which passed, but those tests do not establish live provider availability or live geometry parsing for these requested searches.

## 8. Corridors, Segments, AI, and RHI

### Corridors and segments

The GIS summary, coverage, national overview, bbox road-segment, and road-search endpoints returned 200. Live `road_segments` and `road_corridors` each contain zero rows, so there is no operational road geometry on which to validate matched segment details, corridor relationships, nearest-road output, or live geometry serialization. No sample road data was added.

### YOLOv8

There is no standalone live model-readiness GET endpoint; the implemented damage-detection API is a protected POST route and was not called. The configured default points to an absent `.onnx` path, but `resolve_ai_model_path()` intentionally checks its sibling `.pt` file. The existing `rdd2022_yolov8s.pt` and showcase image were present. A local, non-persistent inference using the application-configured path resolved to `.pt` and completed with Ultralytics, returning one crack detection. No report or detection was persisted.

### Road Health Index

RHI v2 calculations and factor separation passed the existing SQLite tests. The implementation uses defect severity, evidence density, surface vulnerability, road importance, and maintenance mitigation; missing surface data receives a neutral status. The schema has no road-age or traffic-volume field, so these signals are not fabricated or used. Live RHI behavior is blocked by zero road segments and no live report/maintenance evidence.

## 9. Changes and Preservation

No application implementation, configuration, migration SQL, or schema file was changed. Two regression tests were added:

- `backend/tests/test_assignment_integration_api.py` — persisted null-road manual-pin API path.
- `backend/tests/test_inspection_api.py` — GPS submission, distance/review persistence, and invalid-coordinate rejection.

Before editing, both original test files were copied to `%TEMP%\srams-test-tmp\phase3a\preserved\` and SHA-256 equality with the active originals was verified. No `.env` file was changed. The report is the only documentation addition for this phase.

## 10. Regression and Syntax Results

The full backend suite was run with temporary SQLite databases. The test process used `DATABASE_URL=sqlite:///D:/SRAMS_TEST_TMP/phase3a/config.sqlite`, left `TEST_DATABASE_URL` unset so the test fixture created per-test temporary SQLite files, set `DB_MIGRATION_ENABLED=false`, and enabled schema creation only inside that isolated test process. The live backend separately ran with bootstrap disabled.

```powershell
$env:TEMP='%TEMP%\srams-test-tmp\phase3a'
$env:TMP='%TEMP%\srams-test-tmp\phase3a'
$env:SRAMS_AUTO_SCHEMA_BOOTSTRAP='1'  # test process only; fixture DBs are SQLite
$env:DB_MIGRATION_ENABLED='false'
$env:DATABASE_URL='sqlite:///D:/SRAMS_TEST_TMP/phase3a/config.sqlite'
Remove-Item Env:\TEST_DATABASE_URL -ErrorAction SilentlyContinue
& '<EDI_1>\tmp_yolo_venv\Scripts\python.exe' -m pytest -o addopts= -q -W ignore::DeprecationWarning
```

Result: **211 passed in 68.53 s**; no failures or skips. The run includes config/TLS, bootstrap safety, GIS, OSM, assignments, inspections, manual location, GPS, AI inference, RHI, and corridor tests. The two new focused integration tests also passed separately: **2 passed in 3.06 s**.

Other checks:

- Python AST syntax check: **115 files parsed successfully**.
- Frontend-facing GIS contract tests: **29 passed, 0 failed** using the existing Node test command.
- Local real-model smoke test: completed; Ultralytics backend; one detection.

An initial suite attempt with bootstrap disabled failed during test fixture setup because the fixture calls guarded `Database.create_all()` for temporary SQLite databases. This was test harness configuration, not an application defect. The suite was rerun with bootstrap enabled only in the isolated SQLite test process and passed. Aiven and local MySQL were not used by pytest.

## 11. Final Feature Status Matrix

| Feature | Status | Evidence and limits |
|---|---|---|
| Backend startup | **Verified** | Flask started on loopback with bootstrap and migrations disabled; stopped after checks. |
| Aiven strict TLS | **Verified** | Actual app configuration; expected endpoint/schema/version/user, CA verification, hostname verification, and nonempty TLS cipher. |
| Authentication | **Partial** | Invalid credentials rejected; protected routes return 401. Valid login and session validation require an authorized test account. |
| Admin dashboard APIs | **Blocked** | Protected requests return 401; no authorized credentials supplied. |
| OSM road discovery | **Blocked live** | Configuration and source verified; live route denied unauthenticated before provider call. OSM unit tests passed. |
| Road corridors | **Verified structurally; no live inventory** | Table/model/index compatibility verified; zero corridor rows. |
| Road segments | **Verified structurally; no live inventory** | Table/model and SRID verified; bbox/search return 200 with empty inventory. |
| Manual-pin assignments | **Verified in isolated SQLite** | API persisted unmatched pin with null road IDs; no Aiven write. |
| Inspection assignments | **Partial** | Live schema/index/FKs verified; protected live retrieval returned 401. Mutation exercised in SQLite. |
| Actual GPS capture | **Verified in isolated SQLite** | Invalid coordinate rejected; valid GPS fields and distance persisted through submission. No live inspection created. |
| Location review | **Verified in isolated SQLite** | `WITHIN_THRESHOLD` review state persisted; live data review blocked by no authorized write and no road records. |
| YOLOv8 readiness | **Verified locally** | Real weights and sample inference completed using resolved `.pt`; protected live API not called. |
| RHI calculations | **Tested in SQLite** | Existing RHI v2 tests passed; live RHI blocked by zero road segments. |

## 12. Remaining Blockers and Explicit Non-Actions

To complete authenticated live verification, provide or authorize a dedicated test account and a bounded read-only testing window. Live OSM queries also require an authorized administration session; the provider was not contacted in this run. Populated road/segment inventory is required for live matching, nearest-road, corridor, and road-based RHI verification.

Not done: no Aiven DDL/DML, migrations 014–018, `create_all()`, `init_db`, migration CLI, OSM discovery provider request, OSM import, corridor backfill, test record creation, backup/restore, application integration writes, React/browser testing, or Android testing. No production data or schema changes occurred.

**Phase 3A conclusion:** safe backend startup, Aiven TLS, schema compatibility, safe unauthenticated reads, local inference, and isolated mutation paths are verified. Full completion remains blocked on authorized live authentication and real operational road data; no unsafe workaround was attempted.

## Prompt 1 Follow-up — Authentication and OSM Provider (2026-12-11)

### Authentication readiness

The external `.env` contains the hosted OSM key variable, but no admin/test-account credential variable names. A repository and handover-document search found no live test credentials. No credentials were guessed, no account was created, and no live login was attempted with an existing account.

The existing browser login contract is `POST /api/auth/login` with JSON fields `department_id`, `administration_id`, and `password`. Success establishes the browser session cookie and returns `authenticated`, `csrf_token`, `session.expires_at`, and `user`. `GET /api/auth/me` validates the session; `POST /api/auth/logout` invalidates it and requires `X-CSRF-Token` for an active session. The protected OSM discovery route requires an `administration` principal. The department-registration route is the account-provisioning entry point; when public registration is restricted it requires an approved bootstrap token or CLI provisioning. It was not invoked.

### OSM request contract correction

Official overpass.ch documentation confirms the hosted key-in-path interpreter endpoint and Nominatim search path already used by SRAMS. It documents interpreter POST requests as form-encoded `data=<Overpass QL>`. The previous client instead sent the raw QL bytes without that form field. Corrected `backend/app/gis/osm_road_discovery.py` to form-encode the query as `data` and set `Content-Type: application/x-www-form-urlencoded; charset=utf-8`. Added `test_hosted_overpass_post_uses_documented_form_encoded_data_field`; the test uses a mocked transport and never contacts the provider. The official [Overpass documentation](https://overpass.ch/docs) supports the endpoint and request format.

The hosted key remains server-side and public fallback remains disabled. The Nominatim URL is documented as `/v1/<KEY>/nominatim/search`, matching the configured route construction. No bounded live Pune/Mumbai/Nagpur/name/reference/viewport query was sent because the required authorized administration session is unavailable.

### Provider plan and intended-use status

As of this report date, overpass.ch states that its free Overpass plan is for evaluation/development, personal, educational, and non-profit use, and does not permit commercial use. The published free limits are 10,000 interpreter calls/month, 30 requests/minute, one parallel query, 60 seconds maximum query time, and 256 MiB maximum memory. Its Starter plan lists commercial use, 100,000 requests/month, two parallel queries, and three-minute maximum query time. Its terms include a temporary exception for accounts created before 2026-10-27 to use free plans commercially through 2026-12-31. See [current terms](https://overpass.ch/legal/terms) and [pricing](https://overpass.ch/pricing).

The configured API key does not disclose the active plan, account creation date, or SRAMS deployment/business context. Therefore plan suitability is **not verified**. A project prototype used only for educational purposes may fall under the free allowance; production/business or paid-client use requires a permitted commercial plan unless the account meets the stated temporary exception. No subscription was changed or purchased.

### Prompt 1 verification results

- Focused configuration, GIS API, and OSM discovery tests after the request-format change: **30 passed**.
- Complete backend suite after the change: **212 passed in 67.84 s**.
- Post-test read-only Aiven check: expected endpoint and `srams_db`; MySQL 8.4.13; TLS certificate and hostname verification enabled; TLS cipher present; 34 tables; row counts remain assignments 3, inspections 4, roads 0, corridors 0, and all three OSM staging tables 0.
- No Aiven DDL/DML, account operation, live provider query, import, backfill, or persistent test record was executed.

The saved pre-change copies for the OSM client and test file are under `%TEMP%\srams-test-tmp\phase3a\prompt1_pre_change\`; their hashes matched the active files before edits.

### Remaining status

Valid login/session verification, authenticated admin and department-scope API checks, live OSM availability/geometry validation, and provider-plan eligibility remain blocked. The minimum first credential is an already authorized, active department Administrator account (Department ID, Administration ID, and password) supplied through an approved secure mechanism. A separate existing Civil Engineer account is needed for the non-admin access-denial check; a second department admin account or approved known out-of-scope resource is needed for a cross-department scope check. The account owner must also confirm the overpass.ch plan and intended production use before live discovery queries are run.

The provider POST contract regression is fixed and locally verified; its live behavior remains unverified until an authorized admin session is available.
