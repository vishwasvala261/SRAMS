# SRAMS Road Data Pipeline Architecture

**Reviewed:** 2026-12-11  
**Scope:** Current GIS preview, batch ingestion and managed road-asset boundary. This document describes the existing architecture and the limited Prompt 2 corrections; it does not authorize production ingestion.

## Components and Responsibilities

| Component | Responsibility | Persistence behavior |
|---|---|---|
| `backend/app/gis/osm_road_discovery.py` | Bounded geocoding/Overpass request, response-size limit, feature identity, geometry checks, metadata/provenance and quality summary | Returns temporary feature collection; no database calls |
| `backend/app/routes/gis_routes.py` `/api/v1/osm/roads/search` | Administration-principal authorization, hosted-provider config and response/error mapping | No candidate or asset write |
| `backend/app/config.py` | Server-side hosted key/base URL, timeout, fallback disabled by default | Reads config only |
| `InspectionLocationPicker.jsx` | Calls protected preview route, presents OSM lines as dashed orange, keeps map pin flow and jurisdiction validation distinct | Preview selection does not create road/segment IDs |
| `backend/app/gis/osm_ingestion/` extractor/provider | Bounded batch/cell extraction (separate from preview search), normalization and staged-way data | Writes only when its explicit staging store is initialized; may be SQLite or configured DB |
| `backend/app/gis/osm_ingestion/staging.py` | Batch, cell and staged OSM way records; validation status, rejected reason, version/tags/geometry | `StagingStore` initializes its schema; never instantiate against production without explicit authorization |
| `backend/app/gis/osm_ingestion/promoter.py` | Dry-run estimate, admin-region association, stable dedupe, segmentation and explicit promotion | Dry-run reads; `promote()` writes GIS production tables |
| `backend/app/gis/segmentation.py` and ingestion geometry | Topology-aware splitting, boundary clipping, projected metric lengths and stable segment records | Produces records for staging/promotion, not preview display |
| `RoadCorridor`, `RoadSegment`, `RoadSegmentSource` | Managed road parent, geographic/physical segment, OSM way provenance | Aiven currently has zero corridor/segment rows |
| `assessment_service.py` | Evidence-based RHI and separate maintenance priority per segment | Only managed segment entities participate; candidate previews are excluded |

## Data Flow: Temporary Preview Versus Managed Assets

```mermaid
flowchart LR
  Admin[Authorized administration session] --> Route[GET /api/v1/osm/roads/search]
  Route --> Provider[Hosted geocoder / Overpass]
  Provider --> Parser[Bounded parser + OSM identity + geometry/metadata checks]
  Parser --> Contract[Temporary GeoJSON preview + provenance + quality summary]
  Contract --> UI[Inspection map: dashed orange OSM preview]
  UI --> Pin[Optional separate manual pin / server jurisdiction validation]
  Contract -. no automatic write .-> Stop((No SRAMS asset created))

  Source[Separately authorized batch source] --> Extract[Cell extraction]
  Extract --> Normalize[Normalize tags, identity and geometry]
  Normalize --> Stage[Isolated OSM staging batch/cell/way tables]
  Stage --> DryRun[Validation, duplicate check, region association, dry-run]
  DryRun --> Review[Future explicit reviewer decision and audit]
  Review --> Promote[Explicit authorized promoter]
  Promote --> Corridor[Road corridor: logical parent]
  Corridor --> Segment[Road segments: bounded physical pieces]
  Segment --> Aiven[(Aiven managed SRAMS assets)]
  Segment --> RHI[Segment RHI / separate priority]
```

The lower ingestion path is not called by the upper preview path. Today the staging/promoter design supports controlled batch conversion, but there is no durable review record that binds an individual preview feature to a named human approval. Until that exists or an approved external review procedure is adopted, do not describe the temporary preview route as a complete auditable asset-creation workflow.

## Entity Relationships and Stable Identity

```mermaid
erDiagram
  OSM_CANDIDATE {
    string osm_type
    int osm_id
    int osm_version
    string timestamp
    json tags
    geometry linestring
  }
  ROAD_CORRIDOR ||--o{ ROAD_SEGMENT : groups
  ROAD_SEGMENT ||--o{ ROAD_SEGMENT_SOURCE : provenance
  ROAD_CORRIDOR {
    string road_id PK
    string road_code UK
    string source_system
    string external_road_id
    string municipality_region_id
    geometry geometry_srid_4326
  }
  ROAD_SEGMENT {
    string segment_id PK
    string segment_key UK
    string road_id FK
    string osm_way_ids
    string primary_osm_way_id
    geometry geometry_srid_4326
    float segment_length_m
    string condition
    string assessment_status
  }
  ROAD_SEGMENT_SOURCE {
    string segment_id FK
    string osm_way_id
  }
  OSM_CANDIDATE }o..o{ ROAD_CORRIDOR : "future reviewed association; no direct preview persistence"
```

- Candidate identity is `(osm_type, osm_id)`. Version/timestamp distinguish the source snapshot when provided. Name/ref/geometry similarity can flag a human review but must not replace OSM identity or merge distinct physical way IDs automatically.
- Corridor identity is SRAMS `road_id`; source identity is constrained by `(source_system, external_road_id)` where supplied. A human/administrative grouping may span differently named way records, so the grouping decision must remain reviewable.
- Segment identity is its SRAMS segment ID and deterministic segment key. Segment rows retain primary/all source way IDs and source records.
- A segment's `road_id` is nullable to represent an unassociated segment; it must not be filled with a guessed corridor.
- Administrative region IDs are separate metadata links. A geocoder result or OSM preview is not proof of municipal jurisdiction.

## Validation and Provenance Boundaries

### Preview validation

The preview API validates finite WGS84 lon/lat coordinates, India bounds, minimum line points, adjacent duplicate coordinates, nonzero line length and a maximum vertex count. It uses a bounding-envelope overlap against the requested bounds, not exact clipping. Suspicious short lines or >20 km point-to-point jumps remain visible as `needs_review`; missing nonessential tags are retained with incomplete metadata. Invalid, duplicate and outside items are counted in the returned validation summary. Preview output includes source/provider, OSM identity/version/timestamp, tags, geometry and bbox information, SRID 4326, request retrieval time, data timestamp if supplied and OpenStreetMap attribution.

The parser currently handles OSM ways as GeoJSON `LineString`; it skips relations and does not emit `MultiLineString`. No geometry repair is performed. The batch ingestion path has richer line/multiline decoding, boundary clipping and metric checks; do not assume preview validation is equivalent to import validation.

### Batch validation

The existing ingestion package normalizes tags and source metadata, records validation/rejection state in staging and has tests for topology, segment length, source/corridor association, repeat import and duplicate guards. The promoter performs a dry-run estimate before a separate promotion method. Promoted roads default to grey/unverified/unassessed; import does not mean inspected or good condition.

### Review-to-persistence boundary

Recommended future sequence:

1. Preserve the selected candidate identity, exact source snapshot and geometry/tag fingerprint.
2. Validate geometry, classification and metadata; retain invalid/review reasons.
3. Resolve region through a trusted SRAMS/admin boundary and show any partial/outside coverage.
4. Check OSM identity and existing SRAMS IDs; flag same-name aliases without automatic merging.
5. Require an authorized reviewer decision and capture actor, decision time and notes.
6. Generate a dry-run corridor/segment result, inspect segment topology and lengths, then obtain required deployment approval.
7. Explicitly promote; preserve original segment UUIDs and prior observations on any later update.
8. Keep new segments unassessed until citizen/AI/engineer evidence supports condition evaluation.

The current batch stage has candidate source data and validation state but no per-candidate human approval ledger. A future additive schema design may be required. Migration 018+ was not created, applied or authorized by this report.

## Bounded Pilot and Error Handling

Pune can use the existing verified active PMC region after checking its source/version. Aiven currently has Pune district and active PMC rows. Mumbai and Nagpur did not match the live region-name lookup, so do not derive jurisdiction from search text. Find/review an authoritative boundary or wait for one to be loaded through a separately authorized process.

After an authorized Administrator session is supplied and the account owner confirms the current provider plan permits the intended use, pilot one small viewport at a time in each city. The service caps area, provider response bytes and feature count. It has a short response cache and retries a transient 429/5xx once; timeout or malformed/oversized responses return a provider error and must not be replaced with fabricated data. There is no pagination guarantee. Keep each result temporary and do not persist it during a discovery-only run.

The current hosted key remains server-side and public-provider fallback is disabled. A key does not establish commercial eligibility. No provider requests were made for this report.

## RHI Ownership

RHI belongs to individual road segments. It incorporates available reports, detections, surface and maintenance evidence; with no qualifying evidence it returns `rhi_score: null`, unverified/grey and unassessed priority. Priority is a separate urgency output. Corridor roll-up behavior is absent from the inspected RHI service, so no corridor health score should be presented. Discovery candidates have no SRAMS segment ID and do not enter RHI.

## Current Live Boundary

Read-only Aiven verification used strict TLS and process-local bootstrap/migration disable flags. Results: Aiven MySQL 8.4.13, schema `srams_db`, 34 base tables, SRID 4326 on admin/corridor/segment geometry, 0 road segments, 0 corridors and 0 records in each of the three OSM staging tables. No migration, `create_all()`, import, corridor backfill, staging write or road-asset creation was executed.
