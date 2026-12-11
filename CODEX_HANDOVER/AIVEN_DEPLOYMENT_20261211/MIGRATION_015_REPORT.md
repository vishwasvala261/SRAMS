# Corrected Migration 015 — 2026-12-11

**Status: NOT INSPECTED LIVE; NOT EXECUTED.**

Local migration source expects `road_corridors`, `road_segments.road_id`, the corridor/segment indexes and FK relationships, with region identifiers using `VARCHAR(36)` and `utf8mb4_0900_ai_ci`. Those are source expectations only; live object definitions and FK compatibility remain unknown because strict TLS validation failed before SQL.

No DDL or corridor backfill occurred. After successful TLS and fresh schema audit, compare every type, collation, nullability, index, FK target and action before applying. Do not backfill automatically as part of this migration report.
