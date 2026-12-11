# SRAMS Hosted OSM GeoParquet National Road Ingestion (`osm_ingestion`)

Independent, resumable national OpenStreetMap road ingestion pipeline designed to expand `srams_db` from Pune-only coverage (`132,307` segments across `53,574` distinct OSM way IDs) to all Indian states and union territories without altering existing Pune UUIDs, geometries, MVT rendering, or `<configured-external-tablespace>` tablespaces.

## 1. Architecture Overview

- **`provider.py` (`OhsomeProviderClient`)**: Queries HeiGIT **ohsome API v2** (`/metadata`, `/health`, `POST /extraction/features.parquet` with `"clip": false` and pinned ISO-8601 `temporalExtent.end`). Enforces `authorization: <OHSOME_API_KEY>`, sliding-window rate limiting (`12 req/60s` client default vs `15 req/60s` API limit), `429 Retry-After` + exponential jitter backoff on `5xx`, `403` quota-pause checkpoints, `504` adaptive cell split signals, and in-memory PyArrow GeoParquet parsing.
- **`grid.py` (`build_india_grid`, `GridCell`)**: Generates deterministic rectangular grid cells intersecting the 36 Indian States/UTs in `admin_regions` (`384` cells at `1.0°`, `1,341` cells at `0.5°`), plus 2x2 quadtree `subdivide()` for dense urban cells.
- **`normalizer.py` (`HighwayPolicy`, `normalize_osm_feature`)**: Normalizes highway attributes, preserves full original OSM tag maps in `raw_tags_json` (including unfamiliar values mapped safely to `network_layer="other"`), populates `road_way_metadata`, and excludes lifecycle states (`proposed`, `construction`, `abandoned`, `disused`, `razed`, `planned`).
- **`geometry.py` (`decode_feature_geometry`, `segment_normalized_way`)**: Validates WGS84 (`SRID 4326`) `LineString`/`MultiLineString` geometries, rejects invalid/out-of-bounds geometries, and segments ways into deterministic `<= 100 m` pieces initialized strictly as unassessed (`condition="grey"`, `assessment_status="unverified"`, `maintenance_priority="unassessed"`).
- **`deduplicator.py` & `staging.py`**: Two-level deduplication (`(osm_type, osm_id)` across unclipped adjacent cells + `primary_osm_way_id` / `road_segment_sources.osm_way_id` protection so existing Pune ways are never duplicated). Supports standalone SQLite staging on `project-local backend/storage/gis` or additive MySQL staging ([`008_osm_ingestion_staging.sql`](../../migrations/008_osm_ingestion_staging.sql)).
- **`promoter.py` (`StagingPromoter`)**: Runs read-only `dry_run_summary()` against target DB and bounded-chunk transactional `promote()` assigning hierarchical `admin_regions`, `road_segments`, `road_segment_sources`, `road_way_metadata`, and `gis_source_mappings`.
- **`checkpoints.py` & `audit.py`**: Atomic checkpoint persistence, graceful operator pause flags, ETA calculation, Pune preservation comparison (`capture_baseline` / `verify_preservation`), and State/UT road coverage reporting.

## 2. Provider Configuration & Quotas (`ohsome-api 2.1.3`)

Set in `<EDI_1>\env\.env` (never in source code or frontend bundles):

```env
OHSOME_API_URL=https://api.heigit.org/ohsome-api/v2
OHSOME_API_KEY=<your HeiGIT API key from https://account.heigit.org/>
```

Observed official API v2 constraints:
- **Authentication**: Mandatory `authorization` header (`HTTP 401` if missing).
- **Rate limit**: 15 requests / 60s sliding window (`HTTP 429`).
- **Timeout**: 240s per extraction request (`HTTP 504` -> triggers adaptive cell subdivision).
- **Daily quota**: `HTTP 403 Quota Exceeded` (`x-ratelimit-remaining`, `x-ratelimit-reset`); HeiGIT Collaborative Plan upgrade is recommended for academic/government/research bulk extractions.
- **Alternative fallback**: Cached `project-local backend/storage/gis\osm\india-latest.osm.pbf` (`1.72 GB`) & `project-local backend/storage/gis\partitions` (Phase 0 local PBF pipeline) or commercial extracts (BBBike GeoParquet Pro / self-hosted `ohsome-planet` -> GeoParquet S3).

## 3. Licensing & Attribution (ODbL)

OpenStreetMap road geometries and tags extracted via ohsome API v2 are governed by the **Open Database License (ODbL)**. Preserve `© OpenStreetMap contributors` and `ohsome / HeiGIT` provenance in documentation, backend exports (`gis_source_mappings`, `gis_import_batches`), and map attributions. Never expose `OHSOME_API_KEY` to browser clients.

## 4. Operator CLI Commands (`backend/`)

```powershell
# Inspect provider, PyArrow, and API key status (read-only)
..\.venv\Scripts\python.exe -m app.gis.cli osm-provider-info

# Preview intersecting India land grid cells (read-only)
..\.venv\Scripts\python.exe -m app.gis.cli osm-grid --step-deg 0.5

# Run a small test extraction into isolated SQLite staging on D:
..\.venv\Scripts\python.exe -m app.gis.cli osm-extract --batch-key gate_b_probe --aoi "77.55,12.95,77.62,13.00" --max-cells 1

# Validate staged ways
..\.venv\Scripts\python.exe -m app.gis.cli osm-validate --batch-key gate_b_probe

# Read-only dry-run comparison against live MySQL + Pune preservation baseline
..\.venv\Scripts\python.exe -m app.gis.cli osm-promote-dry-run --batch-key gate_b_probe

# Inspect / pause / resume national batch
..\.venv\Scripts\python.exe -m app.gis.cli osm-status --batch-key india_ohsome_v2
..\.venv\Scripts\python.exe -m app.gis.cli osm-pause --batch-key india_ohsome_v2

# Explicit promotion (ONLY after Gate D approval)
..\.venv\Scripts\python.exe -m app.gis.cli osm-promote --batch-key india_ohsome_v2 --confirm-promote

# Read-only State/UT coverage and Pune preservation audit
..\.venv\Scripts\python.exe -m app.gis.cli osm-audit
```
