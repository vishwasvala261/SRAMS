# GIS Test Results — 2026-12-11

## Automated tests

- Backend command (from `backend`): with `TEST_DATABASE_URL` unset, `SRAMS_AUTO_SCHEMA_BOOTSTRAP` unset, and `DB_MIGRATION_ENABLED=false`, run `<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q -W ignore::DeprecationWarning --tb=short`. The fixture used temporary SQLite files. Result: exit 0; 202 tests collected, all reached completion, no failures/skips shown.
- Focused LGD subdistrict, OSM discovery, and configuration tests passed during iterative implementation; the final full-suite run below includes the added stale-cache and provider-opt-in tests.
- Full backend suite was first invoked with `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0`, causing test fixtures' isolated SQLite `create_all()` to be correctly blocked. That run is invalid as a regression result; it did not connect to MySQL. The suite was rerun with `TEST_DATABASE_URL` unset (fixture creates temporary SQLite), `DB_MIGRATION_ENABLED=false`, and bootstrap flag unset.
- Final full backend suite: exit 0. `pytest --collect-only` counted 202 tests; the run reached 100% with no failures or skips reported.
- Frontend `npm run build`: exit 0, 184 modules; pre-existing CSS minifier warning at the `flex: 1` token and a large-chunk advisory.
- Frontend Node command: `node --test srams-gis\tests\contracts.test.mjs srams-gis\tests\core.test.mjs srams-gis\tests\react.test.mjs tests\roadSearch.test.mjs src\__tests__\gisFrontend.test.mjs tests\inspectionLocationPicker.test.mjs`. Result: 32 passed, 0 failed, 0 skipped. Includes GIS modules, contract/core/React tests, road search and inspection location-picker tests.
- No browser automation ran; no frontend source was changed.
- `npm run build` regenerated `dist/` from the existing source tree. The earlier snapshot's `dist/` remains untouched; generated bundles differ because the current source tree produces updated content hashes. No frontend source files were modified.

## Live read-only APIs

- India LGD Index states, Maharashtra districts, Pune subdistricts and Pune blocks: each HTTP 200, respectively 36, 36, 14 and 14 records. Upstream source date `07Dec2026` and ingestion timestamp `2026-12-07T12:34:37.592Z` returned.
- Maharashtra official HTTP POST `GetAllDistricts`: HTTP 200, 36 records.
- Maharashtra official HTTP POST `GetTalukasOfDistrict` for district 490: HTTP 200, 14 records. Exact code/name comparison with India LGD Pune subdistrict data: 14/14; parent district code matched.
- Maharashtra official HTTP POST `GetLocalBodiesOfDistrict` for district 490: HTTP 200, 1,406 rows with fields matching the existing adapter. HTTPS GET probe to the documented IP endpoint failed TLS verification (`SSLError`); the supplied official document specifies HTTP only.
- overpass.ch public health endpoint: HTTP 200; health only.
- `overpass-api.de` DNS resolved, but one small read-only Pune bbox road query timed out after about 15.8 seconds. It returned no result and is a failed road-feature test.
- Hosted road API key is not configured, so Pune/Mumbai/Nagpur/name/reference/bbox acceptance road queries were not run through the selected provider.

## Safety

No Aiven or local MySQL connection, SQL, migration, DDL, database read/write, bootstrap, GIS import, backfill, OSM import, backup, restore, or production data operation occurred. The only POST requests were documented public Maharashtra read-only lookup APIs.
