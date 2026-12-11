# Migration 015 Collation Correction

Date: 2026-12-11. Source-only correction; no database was connected.

## Verified mismatch

The last read-only Aiven baseline reports `admin_regions.region_id` as `VARCHAR(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci`. Its six region columns are the targets of `road_corridors` foreign keys. The old migration defined the corridor table with `utf8mb4_unicode_ci`, so its six FK columns would inherit an incompatible collation. The road-ID FK also needs both ends to match.

## Correction made

`backend/migrations/015_road_corridors.sql` now creates `road_corridors` with default collation `utf8mb4_0900_ai_ci`; this makes `region_id`, `country_region_id`, `state_region_id`, `district_region_id`, `subdistrict_region_id` and `municipality_region_id` use the same charset, collation and `VARCHAR(36)` type as `admin_regions.region_id`. `road_id` is also `VARCHAR(36)` under that collation, and the conditionally added `road_segments.road_id` explicitly uses the same charset/collation and nullable type.

The six region relationships and road relationship keep their existing `ON DELETE SET NULL ON UPDATE CASCADE` actions. All reference columns remain nullable. No existing table collation or data is changed by this migration. The migration continues to depend on existing `admin_regions` and `road_segments` (migration 009); it does not depend on 014.

The `RoadCorridor` model now uses the same MySQL table collation and named FK constraints. The `RoadSegment.road_id` MySQL type variant and the legacy compatibility helper in `backend/init_db.py` now use `utf8mb4_0900_ai_ci`, avoiding a later conflicting column definition.

## Preserved original and comparison

The original SQL is preserved at `CODEX_HANDOVER/migration_drafts/015_road_corridors.sql.original`. The original GIS model and `init_db.py` are also copied in that folder. The corrected migration only changes the corridor table collation, the new segment `road_id` collation, and explanatory comments. Existing indexes, FK actions, road identifiers, rollback comments and dynamic existence guards remain intact.

## State-specific preflight (must be rerun before deployment)

Do not apply the file unless all of these are true in the selected target schema:

1. `admin_regions.region_id` is `VARCHAR(36)`, `utf8mb4`, `utf8mb4_0900_ai_ci`.
2. `road_corridors` does not exist, or a complete inspection proves it already matches every corrected column/index/FK definition. An existing partial/mismatched table is a stop condition; `CREATE TABLE IF NOT EXISTS` will not repair it.
3. `road_segments` exists; `road_segments.road_id`, `ix_road_segments_road_id`, and `fk_road_segments_road_corridor` are either all absent or all present and exactly compatible. Any partial subset requires a state-specific repair plan, not a blind rerun.
4. Confirm the six region FK columns are each `VARCHAR(36)`/`utf8mb4`/`utf8mb4_0900_ai_ci`, nullable, and reference `admin_regions.region_id`; confirm `road_corridors.road_id` and `road_segments.road_id` match in type/charset/collation.
5. Confirm the target is Aiven `srams_db`, CA verification is active, a verified backup exists, and startup schema bootstrap is disabled if the backend is started.

## Verification performed

- Source assertions confirmed all six region FKs and both road-ID ends use the corrected collation.
- SQLAlchemy MySQL DDL compilation confirmed `RoadCorridor` table default collation `utf8mb4_0900_ai_ci`, all six named region FKs, and `RoadSegment.road_id VARCHAR(36) COLLATE utf8mb4_0900_ai_ci`.
- No Aiven SQL execution or migration test was performed. Correctness is source-level and target-specific; recheck live metadata before applying.
