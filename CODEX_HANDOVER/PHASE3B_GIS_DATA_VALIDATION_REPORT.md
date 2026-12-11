# SRAMS Phase 3B — GIS Road Data Validation Report

**Date:** 2026-12-11  
**Project:** `<EDI_1>\SRAMS-main-final\SRAMS-main`  
**Result:** Local GIS pipeline validation completed. The OSM preview/API path mismatch and preview provenance/quality contract gaps were corrected. No live OSM request or production write was made.

## Executive Summary

The existing GIS implementation has two separate paths which must remain separate:

1. An authenticated, bounded OSM discovery endpoint returns temporary map previews. It does not create SRAMS road assets.
2. A batch OSM ingestion pipeline stages, validates, segments, associates regions and can explicitly promote records into road/corridor tables.

The location-picker frontend used `/api/v1/gis/osm/roads/search`, but the actual protected backend route is `/api/v1/osm/roads/search`. Both frontend calls now use the backend route. The preview parser now retains OSM identity/version/timestamp/tags, one-way and bounds information, SRID and retrieval provenance; it reports geometry/metadata quality counts, keeps same-identity deduplication and marks suspicious candidates. A mocked regression test covers the contract. No feature is automatically promoted.

Live OSM validation remains **blocked** because the task's two conditions are not met: no authorized administration session was available and provider-plan eligibility/intended commercial use remains unconfirmed. Aiven was inspected read-only using the active application configuration with strict TLS. The database still has 34 tables, zero road segments/corridors/staged OSM rows, and no matching Mumbai or Nagpur region rows.

## GIS Architecture Audit

| Area | Current implementation | Status / boundary |
|---|---|---|
| OSM discovery | `backend/app/gis/osm_road_discovery.py`; bounded India bbox, small place search, provider response and size limits, 100-feature response cap, short cache, one retry for transient HTTP 429/5xx | Implemented; provider calls require administration principal and configured hosted provider |
| Discovery API | `GET /api/v1/osm/roads/search` in `backend/app/routes/gis_routes.py` | Protected; preview response is returned directly and not persisted |
| OSM provider config | Hosted `api.overpass.ch` key is read server-side; public fallback is disabled; Overpass POST uses form field `data` | Implemented; request shape tested with mocked HTTP only |
| Batch extraction/staging | `backend/app/gis/osm_ingestion/` and separate `StagingBase`/`StagingStore`; supports isolated SQLite staging or configured MySQL staging | Implemented; this is distinct from the preview endpoint; constructing `StagingStore` initializes its schema and is outside this task |
| Normalization/validation | OSM tags and geometry normalized in the ingestion package; staging status/rejection reason retained | Implemented for ingestion records; preview now has its own conservative quality report |
| Segmentation | Topological junction splitting; bridge/tunnel layer separation; local metric projection; bounded segment length; stable segment keys | Implemented and fixture-tested |
| Corridor/segment model | `RoadCorridor` is a logical parent with a unique road code and `(source_system, external_road_id)` identity. `RoadSegment` has geometry, OSM way IDs, unique segment key and nullable parent `road_id`; relationship is one corridor to zero-or-more segments | Implemented; assets and segments are distinct entities |
| Region association | Import promoter builds a spatial index from administrative-region geometries and assigns hierarchy IDs to promoted segments | Implemented; assignment depends on trustworthy available boundary data |
| Persistence boundary | Batch promoter has a dry-run inspection path and a separate write/promotion path. The preview route does not call it | Implemented but explicit per-preview approval/audit is not integrated |
| Frontend | `InspectionLocationPicker` uses external preview features and the shared `GISMap`; OSM preview style is dashed orange. UI states OSM IDs are not SRAMS IDs and no asset was created | Implemented; endpoint path corrected and quality shown for selected preview |
| RHI | `compute_segment_rhi_breakdown()` calculates per-road-segment health and separately calculates urgency/priority | Implemented; no corridor roll-up was found. Discovery candidates are outside the RHI input model |

## OSM Discovery Contract and Quality Checks

Preview features now retain:

- Stable external identity: `osm_type`, `osm_id`, `osm_identifier` (`type/id`), and GeoJSON feature ID.
- `osm_version` and source element timestamp when supplied.
- `name`, `ref`, `highway`, `surface`, `access`, `oneway`, and a bounded scalar `osm_tags` object.
- GeoJSON `LineString`, source-provided OSM bounds when valid, derived geometry bounds, and `geometry_srid: 4326`.
- Per-feature `validation_status` and `validation_warnings`; collection-level provider/source, OSM base timestamp, UTC retrieval timestamp, attribution, requested bounds and quality counts.
- Explicit null SRAMS road/segment IDs and `srams_assets_created: false`.

No missing name, reference, surface, version or timestamp is fabricated. Distinct OSM IDs remain distinct even where names or geometry overlap. Repeated `(element type, element ID)` identities in one response are suppressed and counted; the stable identifier supports deduplication between later searches without persisting preview data.

Geometry checks reject malformed/missing/short coordinate arrays, non-finite or out-of-India coordinates, adjacent duplicate coordinates, zero-length lines and lines exceeding the vertex bound. Very short lines, missing highway classification and edges over 20 km are retained only as `needs_review`. Missing nonessential name/reference/surface data is retained as `valid_incomplete_metadata`. The requested-area test uses the geometry envelope (so boundary-crossing roads remain eligible); it is not an exact spatial clip. Out-of-area, invalid and duplicate items are counted, not returned as candidates. OSM ways are represented as `LineString`; relations and `MultiLineString` are not accepted by this preview parser. The batch ingestion path has its own geometry decoding and supports line/multiline handling.

The preview endpoint still caps provider response bytes and feature count. The cap is not pagination: additional features are not guaranteed to be returned. A future pilot should use multiple intentionally bounded viewports only after the live-provider gate is cleared.

## Pune / Mumbai / Nagpur Pilot Design

### Current evidence

- Read-only Aiven query found a verified Pune district record (activation `partial`) and a verified active Pune Municipal Corporation record.
- No `admin_regions.name_key` matches for Mumbai or Nagpur were returned by the city lookup. Do not treat this as proof that no differently named record exists, but there is no database evidence here to use either as an authoritative pilot boundary.
- The project contains the local one-feature PMC boundary file and a pre-existing Southern Pune offline pilot dataset. The local pilot GeoJSON contains 36 road candidate features (LineString and MultiLineString); its report records a 50-road candidate review. Those local artifacts are not Aiven inventory and were not imported or changed.
- Live `road_segments`, `road_corridors`, and all three OSM staging tables currently have zero rows.

### Controlled workflow for each city

1. Establish the city/jurisdiction from an active verified SRAMS region or a reviewed authoritative boundary source. For Mumbai and Nagpur, first locate and verify suitable boundaries; do not infer city limits from geocoding or OSM search results.
2. After the authentication and provider-plan gates pass, choose small map viewports inside the selected boundary. The existing preview API bounds each request and returns at most 100 features; no whole-city or nationwide scan is part of the pilot.
3. Retain each candidate's OSM identity and provider timestamp, validate geometry and metadata, compare identity against existing SRAMS assets, and review name/ref variants and boundary crossings.
4. An authorized reviewer explicitly selects candidates. A preview selection remains a map aid only; it cannot create an asset or establish municipal ownership.
5. Before future persistence, run a local/staging dry-run, resolve administrative association, inspect corridor grouping and segment output, then use a separately approved promoter operation with provenance and unassessed condition defaults.

The same process applies to Pune, Mumbai and Nagpur. The data source and exact bounds must be chosen at execution time from verified region records or a reviewed boundary; this report does not introduce city coordinates or inventories.

## Segmentation, Corridor, Asset and RHI Findings

- Discovery candidate: temporary external OSM preview, identified by OSM element type and ID.
- Corridor: logical parent road (`road_corridors.road_id`), with a unique road code and source/external identifier.
- Segment: physical bounded section (`road_segments.segment_id` / `segment_key`) with WGS84 geometry, way provenance, classification and an optional parent corridor.
- SRAMS road asset: a validated, jurisdiction-associated, managed record. An OSM preview alone is not such an asset.

The existing segmentation path uses topology-aware splitting rather than splitting at every geometric crossing, isolates grade-separated bridges/tunnels, projects to local metric CRS and segments long edges to the configured maximum (100 m in the established pilot). Corridor backfill groups existing segments deterministically and is separate from the preview route. Tests cover segmentation, source-way/corridor association, duplicate protection and repeatable import behavior. No production segment/corridor exists to assess for this run.

RHI is per segment, not per corridor. Without verified inspection/damage evidence, it returns an unassessed state (`rhi_score: null`, grey/unverified, priority unassessed); it does not treat missing evidence as good condition. Priority remains separate from health. Corridor-level RHI aggregation was not found. Candidate roads are excluded until they have become managed segment records; no RHI value is fabricated for a preview.

### Future asset-review gap

The existing ingestion staging schema retains batch/cell state, OSM way identity/version, tags, geometry and validation/rejection state, and promotion timestamp. It is suitable for controlled batch extraction and dry-run promotion, but it is not a review ledger for one temporary preview candidate: it has no explicit reviewer decision, reviewer identity, decision timestamp/reason, or preview-search provenance. If an auditable human-approval workflow is required before promotion, propose a separate additive review record (for example unique OSM identity plus source snapshot, geometry fingerprint, candidate status, administrative target, reviewer, decision time and notes). This would require a separately approved migration; none was drafted or executed here. Do not write preview candidates to Aiven by reusing the current endpoint.

## Frontend Compatibility

The two location-picker calls now target the actual authenticated backend endpoint. External features remain visually distinct (orange dashed line), carry OpenStreetMap attribution, and the selected-candidate panel shows external OSM identity, highway/ref and preview validation state. It also explicitly shows blank SRAMS road/segment IDs. Existing normal pin placement and server-side jurisdiction validation remain separate from OSM discovery. The frontend does not yet show a complete candidate-review queue, corridor ordering, or reviewer duplicate decisions; those belong to a future controlled asset-review flow.

## Tests and Build Evidence

| Check | Result |
|---|---|
| Focused backend GIS tests (`test_osm_road_discovery.py`, `test_osm_ingestion.py`, `test_road_corridors.py`, `test_rhi_v2.py`) | Passed (24 tests) |
| Complete backend suite: `<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q -W ignore::DeprecationWarning` | Passed, exit 0; 213 collected test cases |
| Frontend GIS Node contracts: `node --test srams-gis\tests\contracts.test.mjs srams-gis\tests\core.test.mjs srams-gis\tests\react.test.mjs tests\roadSearch.test.mjs src\__tests__\gisFrontend.test.mjs` | Passed 30/30 |
| Python AST syntax check for changed backend source and test | Passed, 2 files |
| Isolated Vite build: `npm run build -- --outDir %TEMP%\srams-test-tmp\phase3b-dist` | Passed, 184 modules; existing CSS minifier warning near source line 7332 and large-chunk advisory |

All backend tests use project test fixtures/disposable SQLite. Provider HTTP was mocked in unit tests. The form-encoded hosted Overpass `data` field regression remains covered. No live OSM provider test ran.

## Read-Only Aiven Verification

The application factory was created with process-local `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` and `DB_MIGRATION_ENABLED=false`. SQL was read-only; no migration, `create_all()`, import, staging write or backfill command ran.

| Check | Verified result |
|---|---|
| Endpoint identity | `mysql-22f1fd88-srams.b.aivencloud.com:28296`, schema `srams_db`, user `avnadmin` |
| Server | MySQL `8.4.13`; `DATABASE()` = `srams_db`; authenticated user `avnadmin@%` |
| TLS | CA configured; `ssl_verify_cert=True`, `ssl_verify_identity=True`; session TLS cipher nonempty |
| Base tables | 34 |
| `road_segments` / `road_corridors` | 0 / 0 |
| `osm_ingestion_batches` / `osm_ingestion_cells` / `osm_staged_ways` | 0 / 0 / 0 |
| `inspection_assignments` / `inspections` | 3 / 4 |
| Spatial metadata | `admin_regions.geometry`, `road_corridors.geometry`, `road_segments.geometry` are SRID 4326 |
| City region lookup | Pune district (partial) and Pune Municipal Corporation (active); no matching Mumbai or Nagpur names returned |
| Migrations | Source files 014–017 remain present; deployed schema artifacts and table/column compatibility were previously verified in the Phase 3A report. No migration was run in this task. |

The local `.env` and provider key were not modified or printed. The first read-only inspection harness had a local attribute-name error before it opened a DB session; it made no connection. The corrected read-only check then verified the results above.

## Live Provider Gate and Remaining Dependencies

No authorized Administrator session was available, and the account owner has not confirmed provider plan eligibility or intended deployment category. Therefore no live provider request was attempted, even though the hosted key is configured. The API key does not establish commercial permission. No public Overpass fallback was enabled.

Remaining work before a live three-city pilot: obtain the approved administrator session via the secure local mechanism; confirm current provider plan and intended use are permitted; establish authoritative Mumbai/Nagpur pilot boundaries; choose small bounded viewports; run provider validation only through the protected application route. Any auditable preview-review persistence requires a separately approved schema design/migration.

## Files Changed and Preservation

Source/test changes:

- `backend/app/gis/osm_road_discovery.py` — preserve OSM provenance and expose bounded quality classification/counts.
- `backend/tests/test_osm_road_discovery.py` — mocked regression coverage for identity, metadata, geometry, duplicates and bounds.
- `src/components/inspections/InspectionLocationPicker.jsx` — correct endpoint and display selected-preview quality.
- `src/__tests__/gisFrontend.test.mjs` — lock the frontend/backend route and preview distinction contract.

Before editing, exact SHA-256-verified copies of these four files were saved under `%TEMP%\srams-test-tmp\phase3b-prechange-20261211\`.

## Production Non-Actions

No OSM provider request, database DDL/DML, migration 018+, OSM import, corridor generation/backfill, staging write, asset creation, credential/authentication bypass, restore, browser E2E test or Android build occurred. Existing Pune boundary and pilot files and the original backup were left untouched. The active Aiven road and corridor inventory remains empty based on the read-only counts above.
