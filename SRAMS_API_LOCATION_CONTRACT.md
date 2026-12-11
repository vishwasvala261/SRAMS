# SRAMS API Location Contract

Date: 2026-12-11 (Asia/Kolkata)  
Scope: inspected existing GIS APIs and target shared location/inspection contract. Proposed routes and migration-dependent fields are clearly marked; they are not represented as live or database-ready.

## Shared rules

- CRS: WGS84 / SRID 4326. JSON uses explicit `latitude` and `longitude`; GeoJSON/WKT coordinates remain `[longitude, latitude]`.
- Reject nonnumeric, nonfinite, or out-of-range coordinates (`-90..90` latitude, `-180..180` longitude). Never silently swap axes.
- Metric distances use geodesic/projected calculations. Each location result contains source, resolution time, match state, applicable region chain, and evidence/provenance when available.
- Use current common API envelope (`success`, `data`, error code/message/fields). New routes must keep it and use bounded pagination and request limits.
- All region, road, engineer and assignment identifiers supplied by clients are untrusted until reloaded and checked against server-side authorization.

## Existing inspected APIs

| Method/path | Auth/scope | Existing inputs and behavior | Live dependency / gap |
|---|---|---|---|
| `GET /api/v1/regions` | Public region metadata; rate-limited by app | `region_type` CSV, `parent_id`, `q`, `include_geometry`, `limit`, `offset`. Returns serialized region IDs, type, parent, codes/status, bbox and optionally geometry. | Generic hierarchy query. Aiven has only three region rows. |
| `GET /api/v1/regions/{region_id}` | Public region metadata | `include_geometry`; details/bbox/optional geometry. | Generic. |
| `GET /api/v1/regions/{region_id}/children` | Public region metadata | Returns parent and actual children. Current route has no pagination/search; scale gap for wards/villages. | Must add bounded `limit`, `offset`, and `q` before nationwide child lists. |
| `GET /api/v1/road-segments` | Public roads subject to query/coverage behavior | Bbox/filter query, GeoJSON features and pagination/limits. | Zero road rows in Aiven. |
| `GET /api/v1/road-segments/search` | Public search; staff scope is enforced when authenticated | Road query, optional region/highway/condition/priority/location filters and result limit. | Database road data required; no authoritative geocoder. |
| `GET /api/v1/road-segments/nearest` | Staff authentication and authorized GIS scope required | `lat`, `lon`, optional `max_distance_m` (bounded to 100m; default 35m). Returns `matched`, `status`, distance, segment and region metadata when matched; currently returns unmatched without region resolution if no road candidate. | Zero roads; no manual-pin jurisdiction resolution. |
| `GET /api/v1/roads`, `GET /api/v1/roads/{road_id}`, `GET /api/v1/roads/{road_id}/segments` | GIS request policy; staff requests scoped | Corridor search/detail/segments. | 015 corridor schema pending in Aiven. |
| `GET /api/v1/gis/coverage`, `/gis/national-overview`, `/gis/summary`, `/gis/tiles/{z}/{x}/{y}.mvt` | Read-only public/authorized GIS scope as configured | Coverage, hierarchy summary, viewport/vector tiles. | Current boundary-only data; no road features in Aiven. |
| `GET /api/v1/gis/principal` | Authenticated staff | Returns role and authorized region IDs/context. | Scope inputs must be used by every protected operation. |
| `POST /api/admin/inspections/assignments` | Admin session + department authorization | Current payload uses road ID/name, text location, engineer, deadline, plus optional map selection fields. Server validates a road segment only when a segment ID is present. | No road assets; unmatched pin is blocked by UI and manual coordinates are not independently jurisdiction-validated. Assignment fields need 016. |
| Engineer inspection routes under `/api/engineer/inspections/*` | Engineer authentication; own assignment/inspection checks | Existing draft, evidence, photo upload and submit workflow. | Current API does not preserve assignment target separately from engineer's actual location or return discrepancy state. |

## Proposed shared resolution API

`POST /api/v1/locations/resolve` (staff-authenticated for jurisdiction-restricted callers; request limit and rate-limit applied).

Request:

```json
{
  "latitude": 18.5204,
  "longitude": 73.8567,
  "accuracy_m": 12.0,
  "source": "map_pin",
  "requested_region_id": "optional-srams-region-id",
  "include_road_candidates": true
}
```

Response `data`:

```json
{
  "coordinates": {"latitude": 18.5204, "longitude": 73.8567, "srid": 4326},
  "source": "map_pin",
  "accuracy_m": 12.0,
  "resolved_at": "ISO-8601 timestamp",
  "regions": [{"region_id": "...", "name": "...", "region_type": "...", "verification_status": "verified"}],
  "road_match": {"status": "matched|ambiguous|unmatched|no_coverage", "distance_m": 8.2, "segment_id": "...", "road_id": null, "candidates": []},
  "provenance": []
}
```

Algorithm: validate → query authorized/bbox candidate polygons → exact point-in-polygon → build the flexible parent chain → select most-specific verified jurisdiction → query nearby road segments and corridors → calculate metric distances → return match/ambiguity/unmatched without inventing identities. If road coverage is absent but the point is inside authorized administrative scope, allow the admin workflow to retain an unmatched manual pin.

## Proposed administrator assignment contract

`POST /api/admin/inspections/assignments` remains the creation route, but its payload should explicitly name assignment intent:

```json
{
  "assigned_location": {
    "latitude": 18.5204,
    "longitude": 73.8567,
    "region_id": "srams-region-id",
    "road_id": null,
    "road_segment_id": null,
    "corridor_id": null,
    "source": "manual_pin",
    "selection_method": "map_pin",
    "match_status": "unmatched",
    "match_distance_m": null
  },
  "assigned_engineer_id": "engineer-id",
  "deadline": "ISO-8601 timestamp",
  "requirements": {}
}
```

Server steps: authenticate admin → fetch allowed regions → validate requested region is allowed → resolve point jurisdiction → ensure resolved jurisdiction is within scope → re-match supplied segment/corridor and reject mismatched client claims → validate engineer jurisdiction → validate deadline/requirements → persist assignment and audit history atomically → notify engineer → return saved assigned location. If no road is available, persist `road_id/road_segment_id/corridor_id = null` and status `unmatched`; do not fabricate a road ID. Legacy text fields may remain during transition but are not authority.

Response includes `assignment_id`, `assigned_location` (including source, region chain, and match status), engineer summary, deadline/status, creation actor/time, and history reference.

## Proposed engineer actual-location and discrepancy contract

The engineer reads the original assigned location as read-only. A user-initiated capture or map correction writes a separate actual location, for example through `POST /api/engineer/inspections/{inspection_id}/actual-location`:

```json
{
  "actual_location": {
    "latitude": 18.5210,
    "longitude": 73.8570,
    "gps_accuracy_m": 18.0,
    "captured_at": "ISO-8601 timestamp",
    "source": "device_gps",
    "camera_bearing_deg": 182.0
  }
}
```

Persist actual values separately from assignment values. Return assigned and actual location blocks plus calculated `discrepancy_m` and status `WITHIN_THRESHOLD`, `REVIEW_REQUIRED`, `LOW_ACCURACY`, or `UNVERIFIED`. Use existing `GIS_GPS_MAX_ACCURACY_M` (50m default) for low-accuracy classification; proposed configurable discrepancy threshold is `SRAMS_INSPECTION_DISCREPANCY_THRESHOLD_M` (100m default). Do not reject a submission solely for low GPS accuracy; require authorized review when discrepancy exceeds threshold. Provide an admin review action with actor, reason, timestamp and previous/new values.

Migration 016's `inspection_assignments` fields represent administrator-assigned location; corresponding fields on `inspections` represent actual observed location. A separately reviewed additive migration must provide actual accuracy/capture/bearing and discrepancy/review data. Neither migration has been applied to Aiven. See `SRAMS_AIVEN_MIGRATION_PLAN.md`.

## Error behavior

Use stable errors: `INVALID_COORDINATES`, `REGION_NOT_FOUND`, `JURISDICTION_FORBIDDEN`, `ENGINEER_OUT_OF_SCOPE`, `NO_ROAD_MATCH`, `AMBIGUOUS_ROAD_MATCH`, `GIS_COVERAGE_UNAVAILABLE`, `ASSIGNMENT_CONFLICT`, `INVALID_DEADLINE`, `GPS_ACCURACY_LOW`, and `LOCATION_REVIEW_REQUIRED`. `NO_ROAD_MATCH` is a valid manual assignment state when the caller is authorized; it is not an error that fabricates a road.

Every error carries a human-readable message and field-level details where safe. Never return private user location history to a caller without ownership/role authorization.

## Testing and evidence

Use multi-state fixtures and fake geometries for urban, rural, boundary, overlapping-region and no-road cases. Test invalid axis/ranges, ambiguity, authorized/unauthorized scope, engineer scope, no-road manual pin, assignment immutability, actual-vs-assigned separation, 50m accuracy boundary, 100m discrepancy boundary, review/audit and pagination. Live Aiven tests remain blocked until required schema approval and a verified backup; tests against SQLite do not establish Aiven schema compatibility.
