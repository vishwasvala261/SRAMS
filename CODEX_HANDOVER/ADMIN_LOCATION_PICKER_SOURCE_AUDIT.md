# Administrator Location Picker Source Audit

Audit date: 2026-12-11. Source-only inspection; no DB connection.

## Existing UI

- `src/pages/admin/AdminScheduleInspection.jsx` is the existing Assign Inspection page.
- The Road ID field remains the parent form field. Its input row already contains Road Lookup and a “Select Location on Map” button; the picker is opened from this page and its confirmed selection is passed into the existing `createAdminAssignment()` request.
- `src/components/inspections/InspectionLocationPicker.jsx` is shared with engineer inspection. It currently embeds road-only `MapSearch`, map click pinning, nearest-road lookup, manual pin confirmation, and selection summary. It has no independent locality search, selected-area state, or boundary availability state.
- `GISMap` and `RoadSegmentLayer` already support Leaflet click handlers, selected marker, selected region GeoJSON and fit-to-bounds/center navigation. Existing OSM/MapTiler basemap fallback is reusable.

## Existing backend/API

- `GET /api/v1/regions?q=...` searches `AdminRegion.name`, optionally returns geometry, but is not authenticated or jurisdiction-filtered. It must not be used directly for this picker.
- `GET /api/v1/regions/<id>/children` returns hierarchy children without staff jurisdiction enforcement.
- `GET /api/v1/road-segments/nearest` authenticates staff and constrains candidate road segments using the authenticated `gis_scope`; it returns the road match and inferred region for matched road results. An unmatched response is about road matching and is not proof that a pin is in jurisdiction.
- `validate_inspection_location()` validates matched road segment/point, or validates an unmatched point against the department's active verified authorized region polygon. It is currently only called from assignment/inspection services, not exposed as a read-only picker validation API.
- `resolve_department_gis_scope()` maps the authenticated department to authorized municipality, district fallback, and state IDs. The route helper `_resolve_staff_principal_from_request()` provides verified staff context.
- `AdminRegion` stores SRID 4326 spatial geometry plus bounds, parent, region type, source, verification and activation status. `RoadSegmentLayer` only renders the region geometry passed to it; no geometry is fabricated there.
- There is no existing external place-search/geocoder provider abstraction or configured place-search provider in source configuration.

## Geographic data availability

Historical read-only Aiven inventory reports only three administrative polygons (Maharashtra, Pune district and Pune Municipal Corporation), with no locality/ward records. That earlier database snapshot is historical and was not revalidated during this source audit. The code supports dynamic search among available `AdminRegion` records but cannot guarantee searches such as Swargate or Bibwewadi without corresponding data or an external provider.

No hardcoded locality arrays or polygons are present in the inspected picker. The prior picker defaulted to India and displays only a selected road segment, not a searched area boundary.

## Required implementation changes

1. Add authenticated, jurisdiction-scoped locality search over existing `AdminRegion` data, including boundary metadata only for verified geometry.
2. Add a read-only authenticated pin validation endpoint that separates jurisdiction validation from road-match status.
3. Add an optional server-side place-provider adapter only when deliberately configured with an identifying contact/User-Agent; make search user-submitted (not autocomplete), bounded to jurisdiction, rate-limited and cancellable/stale-safe. Do not use external result geometry as an authoritative jurisdiction boundary.
4. Replace the picker’s road-only search with independent area search, preserve road ID input/lookup, keep selected search area distinct from pin and validation state, and require backend validation of the exact current coordinates before confirmation.
5. Add route, location-validation, picker and parent-form integration tests.

## Risks and constraints

- Search result locality and exact pin jurisdiction are separate. A search result must not grant authority to the selected point.
- Dynamic database search can only return names actually present in GIS data. Missing locality data must be surfaced; no synthetic locality or boundary is permitted.
- External search result geometry is not necessarily an authoritative administrative boundary. If it is not verified SRAMS geometry, report it as an unverified provider extent or omit its outline.
- No schema migration is needed for picker search or read-only point validation. Existing migration 016/017 activation remains prohibited and unrelated.
