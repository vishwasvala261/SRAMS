# Nationwide GIS Source Resolution — Current Architecture

## Implemented request paths

```text
Authorized map user
  ├─ Internal SRAMS road/segment APIs → SRAMS-owned database (not accessed in this task)
  ├─ Temporary OSM discovery → authenticated `/api/v1/gis/osm/roads/search`
  │    ├─ configured overpass.ch key → hosted geocoder + bounded Overpass QL → validated GeoJSON
  │    └─ explicitly enabled public Overpass fallback → bounded Overpass QL
  └─ Administrative directory → `/api/locations/{states,districts,subdistricts,bodies}`
       ├─ India LGD Index mirror (keyless; states/districts/subdistricts/blocks)
       ├─ Maharashtra official LGD HTTP POST (districts/talukas/local bodies)
       └─ NAPIX adapter only when its three server-side settings are configured
```

## Identifier and storage boundaries

External OSM `way/<id>` or `relation/<id>` remains in the OSM namespace; the existing response leaves `srams_road_id` and `srams_segment_id` null where no verified link exists. Road discovery results are bounded and temporary; they do not create SRAMS road assets. Administrative identifiers remain source codes and include parent district/state values when provided. A code is never manufactured to satisfy a missing parent.

## Pune-first routing status

The architecture does **not** currently prove that Pune searches resolve to the reported PMC inventory first. The inventory file was not located, and no database was queried. The present internal SRAMS road data may be used through existing internal GIS APIs where deployed, while external discovery remains OSM-derived. A PMC-first resolver should only be declared after the source dataset is located, inspected, and integrated under a separately approved data operation.

## Reliability and caching

OSM: bounded India bbox, bounded feature count/response bytes, one retry on 429/5xx, in-process short response cache, OSM attribution, no persistence. Hosted provider is opt-in by server-side key. Public fallback defaults off. No circuit breaker or cross-process shared cache was added; use shared caching/rate controls before multiworker scale. Health endpoint success is not proof of feature-query availability.

LGD: in-process TTL cache; subdistrict cache also retains the last successful value for explicit stale fallback with source timestamp. API documents 100 requests per 15 minutes per IP; a shared rate gate is needed for a multiworker deployment with high dropdown traffic. Source date/ingestion/license metadata are preserved for subdistrict results. Older administrative endpoints need the same metadata treatment.

## Remaining integration dependencies

1. Configure hosted road API key (and paid plan for business/production use) then complete six live road-feature tests.
2. Provide the PMC dataset and inspect it locally before preparing a source-specific import manifest.
3. Add cross-process provider caching/rate limiting/circuit breaker and operational health telemetry before production scale.
4. Verify a maintained source for all administrative responses and complete HTTPS assessment for Maharashtra public endpoints.
5. Aiven/production database integration and migrations remain expressly outside this task.
