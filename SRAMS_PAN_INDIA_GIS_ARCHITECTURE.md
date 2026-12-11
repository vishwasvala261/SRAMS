# SRAMS Pan-India GIS Architecture

Date: 2026-12-11 (Asia/Kolkata)  
Scope: target architecture based on inspected code and live Aiven baseline. This document distinguishes code capability from live data coverage.

## Current inspected state

- Backend: Flask/SQLAlchemy GIS models and services under `backend/app/gis`, `backend/app/models/gis.py`, and `backend/app/routes/gis_routes.py`.
- Frontend: reusable Leaflet GIS workspace in `srams-gis/react`, TypeScript client/contracts in `srams-gis/core` and `srams-gis/contracts`, consumed by website adapters in `src/components/gis`.
- Native client: Kotlin GIS SDK and Android citizen-report app using MapLibre and backend APIs. The Android app is citizen-facing; it is not an admin/engineer assignment client.
- Database: Aiven MySQL 8.4.13, schema `srams_db`, spatial columns SRID 4326. It has 30 tables/107 rows and three Maharashtra/Pune administrative boundaries, but zero road segments, source records, road metadata, or import batches. `road_corridors` is absent. See `SRAMS_AIVEN_CURRENT_BASELINE.md`.
- Existing road/corridor, segmentation, RHI, report, and import code exists. It must not be presented as nationwide data coverage.

## Canonical geographic model

### Administrative regions

`AdminRegion` remains the canonical region entity: immutable SRAMS UUID, name/name key, region type, optional admin level, parent pointer, country code, boundary geometry, bounds, verification/activation fields and source context. It is a tree with no fixed depth; application code must traverse actual parent/child relationships rather than assume state → district → subdistrict → municipality.

External identifiers are namespaced by source and stored through `GisSourceMapping`; official LGD codes remain nullable unless verified. Names are labels, never primary keys. The current single `parent_region_id` cannot express every overlapping administrative/governance relationship (for example, partial local-body coverage). A future approval-gated relationship table should distinguish administrative parentage from spatial or governing-body overlap and include source, validity dates and verification status.

### Roads and provenance

- `RoadCorridor`: stable SRAMS road identity, optional source ID, region associations, corridor geometry/bounds and active status. This model is present in source; migration 015 is pending on Aiven.
- `RoadSegment`: stable UUID independent of OSM way IDs or names, segment geometry, metric length, classification and condition/assessment state. A nullable parent corridor link is introduced by 015.
- `RoadSegmentSource`: source way/node IDs and raw source tags; `RoadSegmentRelationship` preserves split/merge/re-import lineage.
- `RoadWayMetadata`: names, aliases and references are searchable metadata, not identity.
- `GisImportBatch` and `GisSourceMapping`: track data provenance and external identifiers. A structured source registry with owner, license, geographic scope, update frequency and verification remains a design requirement; current tables do not provide its full catalog.

The existing segment model stores fixed columns for state, district, subdistrict and municipality. Those columns can remain indexed compatibility hints, but generic jurisdiction logic should use a flexible region membership/relationship model so wards, villages, gram panchayats, talukas, tehsils, autonomous councils and future region types do not require another fixed-depth column.

### Location-bearing business records

- Administrator-selected assignment location is immutable assignment intent until an authorized correction/reassignment is audited.
- Engineer actual inspection location is a distinct evidence record. It must never overwrite the assigned target.
- Citizen report coordinates are independent user-provided evidence and are not proof of road condition until matched/reviewed.
- AI detections remain separate from citizen labels and engineer-verified assessments.
- Each location stores WGS84 coordinates, source, accuracy when available, capture time, resolved hierarchy, match state and provenance.

The present models do not yet separate assigned coordinates from actual inspection coordinates. Migration 016 is pending and approval-gated; it does not by itself provide all GPS accuracy, capture-time, bearing and discrepancy fields required by the workflow. A detailed draft is in `SRAMS_AIVEN_MIGRATION_PLAN.md`.

## Coordinate and jurisdiction rules

- API coordinate fields are named `latitude` and `longitude`; Leaflet positions use `[lat, lon]`.
- GeoJSON, WKT and MySQL geometry coordinate order is `[longitude, latitude]` (x/y).
- Persist geographic geometries with SRID 4326. Use a suitable projection or geodesic routine for metres; never subtract degrees as distance.
- Reject non-finite or out-of-range coordinates. Keep the input source/accuracy and avoid inventing coordinates or identifiers.
- For a coordinate lookup: validate → indexed bounding-box candidates → exact point-in-polygon → build actual parent chain → select most specific verified applicable region → query roads within a bounded radius → calculate metric distance → return matched/ambiguous/unmatched state plus provenance.
- Admin/engineer access is enforced server-side against authorized region ancestry/membership. A client-supplied region or segment ID is untrusted until revalidated.
- If road data is absent, a manual assignment may be accepted only after point-in-region and user/engineer scope checks; road association remains null/unmatched.

## API and application service boundaries

The existing single Flask GIS blueprint and shared `gisClient` are the geographic service boundary. Existing endpoints include region list/detail/children, road/segment search and details, nearest segment, viewport queries, coverage/overview, MVT, principal, citizen reporting and maintenance.

Future APIs should use one response/error envelope and define authentication, scope, pagination, validation and provenance consistently. The API contract document distinguishes existing routes from proposed location-resolution, region-search, assigned-location, actual-location and discrepancy operations. No module should call a geocoder, map tile service or SQL query as its own authoritative location resolver.

## Universal frontend and clients

`SramsGisWorkspace` is the shared web map/search/coverage/road-layer assembly. The region selector now follows any available child depth, while the current children API still needs pagination/search for large ward/village sets. Shared building blocks should expose geographic scope, auth context, selection constraints, edit/read-only mode, loading/error/data-availability state, GPS accuracy and attribution.

Admin schedule uses `InspectionLocationPicker`; engineer scheduled assignments display the assigned map location read-only. The workflow remains incomplete because actual GPS capture/discrepancy is not separate and manual unmatched pins are currently blocked. Android is a separate citizen client sharing Kotlin contracts; location permissions are requested only for a user-initiated report, not continuous background tracking.

## Provider responsibilities

Keep these separate: basemap tiles (OSM/MapTiler), geocoder, router, administrative boundary sources, road network sources, and the SRAMS authoritative spatial database. A tile or geocoder result is never automatically a SRAMS road asset. Use configured provider credentials, attribution, rate limits, bounded retries, health/error states and caching. Do not depend on a community endpoint as unrestricted production infrastructure.

## Coverage, ingestion and performance

Coverage is computed independently for boundaries, verified administrative hierarchy, roads and operational use. A boundary alone is not road coverage. Region states should distinguish `NOT_IMPORTED`, `IMPORTED`, `PARTIAL`, `VERIFIED`, `ACTIVE`, `OUTDATED`, and `INCOMPLETE`; expose only states supported by actual batch/asset evidence.

For maps, request only viewport features: low-zoom generalized boundaries/overview, zoom-tiered vector tiles, and detailed roads only at suitable zoom. Validate bbox/zoom, apply authorization before feature serialization, use spatial indexes and pre-filter bounds, paginate non-tile endpoints, and cache only safe public data. Keep per-request query time/row limits and avoid loading the national network into the browser.

Each import is source/license checked, checksum/CRS/geometry validated, mapped to verified regions, de-duplicated, segmented, linked to stable IDs, staged for dry-run review, and reported with inserted/updated/rejected counts and batch provenance. Aiven/nationwide imports remain separately approval-gated.

## Security, privacy and write boundary

Apply least-privilege region access, backend jurisdiction enforcement, audit history for assignment changes, privacy-protected citizen/engineer locations, image privacy processing and rate limits. Do not collect continuous location trails. No Aiven schema/data write is authorized by this architecture. Before any live write: verify Aiven/TLS, fresh schema/count baseline, complete verified backup and restore feasibility, reviewed exact DDL, and explicit authorization. Keep `DB_MIGRATION_ENABLED=false` and set `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` for every backend process.

## Verified work and remaining dependencies

- Current checkpoint removed a stale Pune road count from `MapSearch`, replaced Pune picker default with the India view, removed the hard-coded PMC south-center from GIS principal viewport, and made the workspace region selector data-driven by hierarchy depth.
- Frontend production build passed (184 modules) and GIS JavaScript suite passed 29/29. Existing CSS syntax and bundle-size warnings remain.
- Aiven has no road assets; live road matching, segment details, RHI and corridor workflows cannot be verified against it.
- Approval-gated DDL and no-data limitations are detailed in `SRAMS_AIVEN_MIGRATION_PLAN.md` and `SRAMS_REMAINING_TASKS.md`.
