# Collation Analysis — 2026-12-11

## Verified live definitions

- All 30 existing base tables use `utf8mb4_0900_ai_ci` as their table default collation.
- `admin_regions.region_id`: `VARCHAR(36) NOT NULL`, character set `utf8mb4`, collation `utf8mb4_0900_ai_ci`, primary key.
- `road_segments.segment_id`: `VARCHAR(36) NOT NULL`, `utf8mb4_0900_ai_ci`, primary key.
- `road_corridors` is absent, so its `region_id` cannot be compared live.

## Migration 015 compatibility

Corrected 015 declares the corridor table default as `utf8mb4_0900_ai_ci`, uses `VARCHAR(36)` region IDs, and defines `road_segments.road_id` as `VARCHAR(36)` with the same character set/collation as the planned corridor key. The live `admin_regions.region_id` definition matches that target. This is a compatible source-level preflight; 015 remains unapplied and no FK has been created.

No collation alteration is indicated by the observed Aiven definitions. Verify again immediately before any approved migration because the live schema may change.
