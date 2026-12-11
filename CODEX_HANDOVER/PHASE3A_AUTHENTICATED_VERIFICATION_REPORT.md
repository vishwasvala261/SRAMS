# SRAMS — Phase 3A Authenticated Verification Report

**Date:** 2026-12-11  
**Outcome:** Completed safe follow-up work; authenticated live tests and actual OSM provider queries remain blocked by unavailable authorized credentials. A documented OSM request-format defect was fixed and regression-tested. Aiven remains unchanged.

## 1. Executive Summary

No authorized live administrator or engineer credentials were present in the approved environment, and no test credentials were found in the handover documentation. Accordingly, no valid live login was attempted, no protected endpoint was bypassed, and no production account was created or changed.

Source review found that the hosted overpass.ch key path and Nominatim URL match the provider's documented contract, but the Overpass interpreter POST body did not: it sent raw QL rather than a form field named `data`. The client now form-encodes the query and declares the form content type. A mocked regression test and the full backend suite pass. No live provider request was made.

The provider's current public terms do not permit commercial use on the free plan, with a temporary exception for accounts created before 2026-10-27 through 2026-12-31. The key alone does not establish the plan or account date, and the intended deployment category has not been confirmed; production plan eligibility remains unknown.

## 2. Authentication Readiness

### Credentials and account state

- External environment file exists and configures `GIS_OSM_HOSTED_API_KEY`; its value was not read or printed.
- No environment variable names for admin/test passwords or account credentials were present.
- A search of handover documentation found no live test-account credentials.
- The live database contains pre-existing user accounts, but no authorized passwords were supplied. Existing account IDs or password hashes were not retrieved for this task.
- No account creation, permission change, password reset, or credential guessing occurred.

### Existing authentication contract

The browser-admin flow is implemented at:

1. `POST /api/auth/login` with JSON `{ "department_id": "…", "administration_id": "…", "password": "…" }`.
2. On success, the server sets its browser session cookie and returns `success`, `authenticated`, `csrf_token`, `session.expires_at`, and `user`.
3. `GET /api/auth/me` validates the cookie-backed session and returns the current user and CSRF token.
4. `POST /api/auth/logout` invalidates the session; an active session requires `X-CSRF-Token`.

The department Bearer-token alternative is `POST /api/departments/login` with the same three JSON fields, followed by `GET /api/departments/me` and `POST /api/departments/logout`. The GIS OSM discovery route specifically requires an `administration` principal.

### Minimum existing accounts needed

- One active department Administrator account for login/session tests, admin reads, and OSM discovery.
- One active Civil Engineer account to verify non-admin rejection on admin-only endpoints.
- For an explicit cross-department check, either a second department Administrator account or an administrator-approved known resource outside the first department's scope.

The department registration endpoint (`POST /api/departments/register`) can provision departments. If public registration is restricted, source requires an approved bootstrap token or CLI provisioning. It was not used. Please supply an authorized existing account through a secure local mechanism; do not put its password in a repository or report.

## 3. Protected API Verification

No successful authenticated requests were performed. The Phase 3A unauthenticated checks remain the available live evidence:

| Request | Result | What it establishes |
|---|---:|---|
| `GET /api/v1/roads` | 401 `MISSING_TOKEN` | Staff authentication is enforced. |
| `GET /api/v1/gis/reports` | 401 `MISSING_TOKEN` | Authentication is enforced. |
| `GET /api/v1/gis/maintenance` | 401 `MISSING_TOKEN` | Authentication is enforced. |
| `GET /api/v1/road-segments/nearest?...` | 401 `MISSING_TOKEN` | Staff authentication is enforced. |
| `GET /api/v1/gis/principal` | 401 `MISSING_TOKEN` | Authentication is enforced. |
| `GET /api/admin/inspections/assignments` | 401 `UNAUTHORIZED` | Admin session is required. |
| `GET /api/v1/osm/roads/search?q=Pune` | 401 `MISSING_TOKEN` | Request was rejected before provider access. |
| Invalid dummy `POST /api/departments/login` | 401 `INVALID_CREDENTIALS` | Invalid credentials are rejected; this was a read-only lookup. |

No authenticated response structures, department filters, valid token/session lifecycle, cross-department behavior, or admin dashboard data have been verified live. Relevant local authentication, authorization, GIS and workflow regression tests passed as part of the backend suite.

## 4. Hosted OSM Provider Audit

### Configuration and source

- Hosted base: `https://api.overpass.ch/v1`.
- Hosted API key is configured externally and kept server-side.
- Discovery timeout: 12 seconds.
- Public Overpass fallback: disabled.
- Query bounds and result count are limited by source; discovery results are temporary previews and do not create SRAMS assets.
- Key-in-path interpreter URL construction matches provider docs.
- Nominatim search URL construction (`/v1/<KEY>/nominatim/search`) matches provider docs.

### Defect and targeted correction

The old `_fetch_json()` posted raw Overpass QL bytes to the interpreter. The provider documentation shows POST form data with the query in the `data` field. The implementation now URL-form-encodes `data=<query>` and sets `Content-Type: application/x-www-form-urlencoded; charset=utf-8`.

Regression test added: `test_hosted_overpass_post_uses_documented_form_encoded_data_field`. It uses a mocked `urlopen`; it verifies method, endpoint, content type and decoded query field without contacting the external service. Existing tests verify JSON parsing, WGS84 coordinate ordering, `LineString` output, duplicate suppression, query ranking, size limits, and error behavior using fixtures/mocks.

### Live provider queries and geometry

No live provider call was made. The actual SRAMS route requires an authorized Administrator session, which was unavailable. Therefore Pune, Mumbai, Nagpur, road-name/reference, and bounded viewport searches were not attempted. Live provider availability, API-key acceptance, real provider response parsing, and live result geometry remain **blocked by credentials**. The mocked parser tests are **verified locally**, not live.

## 5. Provider Terms and Commercial Suitability

The official [overpass.ch terms](https://overpass.ch/legal/terms) state that the free plan is for evaluation/development and personal, educational, or non-profit projects; business production use, revenue-generating apps, and paid-client work require a paid plan. The terms state that accounts created before 2026-10-27 may use free plans commercially until 2026-12-31.

The current [pricing page](https://overpass.ch/pricing) lists the Free plan at 10,000 Overpass requests/month, 30 requests/minute, one parallel query, 60-second maximum query time, 256 MiB maximum memory, and no commercial use. The listed Starter plan includes commercial use, 100,000 monthly queries, two parallel queries, and three-minute maximum query time (currently shown at $25/month plus tax). Provider quotas and pricing can change; values above were checked on 2026-12-11.

**Decision:** The active plan, account creation date, and intended SRAMS deployment/business category cannot be read from the configured API key or repo. Plan suitability is **not verified**. If SRAMS remains an educational prototype, the account owner should confirm that use category; if SRAMS is deployed commercially or for a paying client, confirm a qualifying paid plan or the temporary account exception. No purchase or plan change was made.

## 6. Changes and Regression Tests

| File | Finding | Change | Verification |
|---|---|---|---|
| `backend/app/gis/osm_road_discovery.py` | Interpreter POST did not use the provider's documented form field. | Form-encode query as `data` and declare form content type. | Mocked contract regression; 30 focused tests pass. |
| `backend/tests/test_osm_road_discovery.py` | No test asserted the hosted provider POST encoding. | Added `test_hosted_overpass_post_uses_documented_form_encoded_data_field`. | Passed. |

Original copies were preserved under `%TEMP%\srams-test-tmp\phase3a\prompt1_pre_change\` before editing; SHA-256 hashes matched at copy time.

Focused command:

```powershell
$env:TEMP='%TEMP%\srams-test-tmp\phase3a'
$env:TMP='%TEMP%\srams-test-tmp\phase3a'
$env:SRAMS_AUTO_SCHEMA_BOOTSTRAP='1'  # isolated test process only; SQLite fixtures
$env:DB_MIGRATION_ENABLED='false'
$env:DATABASE_URL='sqlite:///D:/SRAMS_TEST_TMP/phase3a/config.sqlite'
Remove-Item Env:\TEST_DATABASE_URL -ErrorAction SilentlyContinue
& '<EDI_1>\tmp_yolo_venv\Scripts\python.exe' -m pytest -o addopts= -q -W ignore::DeprecationWarning tests/test_osm_road_discovery.py tests/test_config_env.py tests/test_gis_api.py
```

Result: **30 passed**.

Complete suite after the source change, with the same isolated SQLite settings:

```powershell
& '<EDI_1>\tmp_yolo_venv\Scripts\python.exe' -m pytest -o addopts= -q -W ignore::DeprecationWarning
```

Result: **212 passed in 67.84 s**; no failures or skips. `DB_MIGRATION_ENABLED=false`; pytest did not use Aiven or local MySQL. Test-only schema creation was enabled only inside the isolated SQLite process.

## 7. Final Aiven Read-Only Verification

After tests, `Config.from_env()` and the Flask application factory were used with `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` and `DB_MIGRATION_ENABLED=false`. Strict CA and hostname verification remained enabled. Read-only checks returned:

| Check | Result |
|---|---|
| Host/port/database/user | Expected Aiven endpoint, port 28296, `srams_db`, `avnadmin` |
| MySQL | 8.4.13 |
| TLS cipher | Nonempty |
| Tables | 34 |
| `inspection_assignments` / `inspections` | 3 / 4 rows |
| `road_segments` / `road_corridors` | 0 / 0 rows |
| OSM staging tables | 0 rows each |

No live schema or row write was executed. The production database remains unchanged by this task.

## 8. Status Matrix

| Area | Status | Evidence level |
|---|---|---|
| Authentication implementation and login contract | **Source-inspected only** | Route, session cookie, CSRF, `/me`, logout inspected. |
| Authorized live credentials available | **Blocked by credentials** | No credential variables or documented test credentials found. |
| Valid login and session lifecycle | **Blocked by credentials** | No live login attempted. |
| Unauthenticated protection | **Verified live** | Protected endpoints returned 401. |
| Admin dashboard and assignment APIs | **Blocked by credentials** | Live access requires Administrator session. |
| OSM key and endpoint configuration | **Source-inspected only** | External key configured; secret value not inspected. |
| OSM interpreter POST contract | **Verified locally** | Fixed and regression-tested with mocked HTTP. |
| Live hosted OSM availability/key acceptance | **Blocked by credentials** | No route request reached the provider. |
| Live feature geometry | **Not tested live** | Mocked geometry/parser tests only. |
| Provider commercial-plan eligibility | **Blocked by provider account/usage facts** | Plan, account creation date, and SRAMS deployment category unknown. |
| Backend regression | **Verified locally** | Full suite 212 passed; isolated SQLite. |
| Final Aiven schema/data baseline | **Verified live, read-only** | Strict TLS; 34 tables; baseline counts unchanged. |

## 9. Remaining Blockers and Next Steps for Phase 3B

1. An owner must provide access to an existing active Administrator account through an approved secure mechanism. To test role rejection, also provide an existing active Civil Engineer account. For cross-department scope checks, provide a second department admin account or an approved out-of-scope resource. Do not send passwords in this report or repository.
2. The account owner must confirm overpass.ch account plan, account creation date if relying on the temporary exception, and whether intended SRAMS use is educational/non-profit or production/commercial.
3. Once authorized, run the five bounded, read-only OSM searches through the SRAMS admin route; inspect sanitized status, feature validity, geometry and attribution. Do not import results or create road assets.
4. Continue only after live authentication/provider and plan status are clear. Phase 3B pilot data validation and any production persistence remain separate from this report and require their own authorization.

## 10. Explicit Non-Actions

No valid-account login, account creation, permission change, migration 018+, production DDL/DML, OSM live query/import/backfill, road asset creation, persistent assignment/inspection/report, paid subscription change, React/browser test, or Android test occurred. No secret or provider key was printed.
