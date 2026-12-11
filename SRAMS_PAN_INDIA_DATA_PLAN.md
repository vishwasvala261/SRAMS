# SRAMS Pan-India Road Data Plan

## 1. Ingestion Pipeline (`backend/app/gis/osm_ingestion/`)
- **Grid & Extraction:** `grid.py`, `extractor.py`, `provider.py` (bounded geographic cells, retry/backoff, HTTP 429/5xx handling).
- **Checkpoints & Staging:** `checkpoints.py`, `staging.py`, `promoter.py` (resumable jobs, staging before promotion).
- **Deduplication & Geometry:** `deduplicator.py`, `normalizer.py`, `geometry.py` (SRID 4326 enforcement, stable OSM-to-SRAMS ID mapping).
- **Coverage Audit:** `audit.py`.

## 2. Live Database Safeguards
- Existing Pune dataset and `<configured-external-tablespace>` tablespaces are preserved.
- Bulk nationwide import is **not** executed without explicit approval.
