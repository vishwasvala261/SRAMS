# SRAMS GIS Baseline Audit — 2026-12-11

## Scope and safety

Active tree: `<EDI_1>\SRAMS-main-final\SRAMS-main`. It has no `.git` repository, so there is no Git working-tree diff or history. Existing source files were copied before edits into this directory's `pre_change_sources` folder. The original project backup and dated snapshots were not touched. No database connection, SQL, migration, import, backfill, startup bootstrap, or OSM road-data import was run.

## Existing GIS implementation found

- `backend/app/gis/osm_road_discovery.py`: bounded India viewport and place/road-name discovery, Overpass QL generation, geometry validation, temporary GeoJSON normalization, attribution, one-retry handling for transient HTTP errors, and in-process response cache. It stores external OSM identifiers separately and does not persist discovered roads.
- `backend/app/routes/gis_routes.py`: authenticated `/api/v1/gis/osm/roads/search` route. A key-gated hosted Overpass selection was added in this task; public Overpass now requires explicit opt-in.
- `backend/app/services/directory_service.py`: keyless India LGD Index adapter for states/districts/blocks, Maharashtra official districts/local bodies adapter, NAPIX adapter gated on all three configuration values, and TTL cache/fallback behavior.
- `backend/app/routes/location_routes.py`: states, districts, body type and local-body routes. This task adds `/api/locations/subdistricts`.
- `backend/app/gis/data/pune_pmc_boundary.geojson` and `backend/app/gis/data/pilot/southern_pune_road_candidates.geojson`: present, but neither is evidence of the reported 1.6 GB PMC road inventory.
- Existing GIS map, vector road, coverage, search, assignment and location-picker functionality was retained. No front-end source was changed.

## Baseline gaps and limits

- Nationwide road feature queries against the prior public Overpass endpoint have timed out. A fresh small bounded request also timed out after about 15.8 s; DNS resolved, and the separate overpass.ch health endpoint returned HTTP 200. The precise cause of the public interpreter timeout remains unknown.
- `overpass.ch` is a viable documented hosted Overpass feature-query product, but its API requires a key. The active `.env` key-presence check reported no configured `GIS_OSM_HOSTED_API_KEY`. Six acceptance road queries therefore remain blocked on configuration and a live feature test.
- India subdistrict API support was documented but was absent from the backend provider, service and routes. Added in this task.
- Existing states/districts/blocks endpoints retain only coarse `source`/`cached` metadata; this task preserves detailed upstream freshness/provenance for subdistrict responses only. Expanding metadata consistently to older administrative response types remains follow-up work.
- NAPIX is present but unconfigured; organization-specific contracts and credentials have not been verified.
- The reported PMC dataset was not found in the targeted scan. No PMC-first live road source can be asserted without that dataset or a database audit.

## Changes made

- `backend/app/services/directory_service.py`: documented Maharashtra taluka endpoint adapter; India LGD subdistrict endpoint adapter; parent checks; provider/source/freshness/license metadata; TTL cache and explicitly marked stale fallback.
- `backend/app/routes/location_routes.py`: subdistrict lookup route with parent filter validation.
- `backend/app/config.py`, `backend/.env.example`: server-side opt-in configuration for overpass.ch key; public Overpass fallback disabled unless explicitly enabled.
- `backend/app/routes/gis_routes.py`: selects hosted Overpass only when key configured, otherwise fails closed unless public fallback is explicitly enabled.
- `backend/app/gis/osm_road_discovery.py`: identifies selected provider and returns upstream OSM data timestamp when present.
- `backend/tests/conftest.py`, `backend/tests/test_lgd_subdistricts.py`, `backend/tests/test_config_env.py`, `backend/tests/test_osm_road_discovery.py`: isolated tests for routes, parent relationships, cache metadata, Maharashtra payload fields and opt-in provider configuration.
- Nine existing source/config/test files were preserved in `pre_change_sources` before editing; the new LGD test file has no pre-existing version.

The frontend build regenerated `dist/`. The previous snapshot's `dist/` was not modified. Pytest also refreshed its generated backend cache; no cache cleanup was run.

See `GIS_TEST_RESULTS.md` for final command results.
