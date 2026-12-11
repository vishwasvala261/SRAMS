# Collation Analysis — 2026-12-11

## Status: LIVE CHECK BLOCKED

The corrected migration 015 source defines `road_corridors` identifiers using `VARCHAR(36)` and `utf8mb4_0900_ai_ci`. The live Aiven connection did not reach SQL because PyMySQL strict certificate verification failed. Thus the actual types, lengths, character sets, collations, nullability and FK compatibility of `road_corridors.region_id` versus `admin_regions.region_id` are **unknown**.

No collation DDL or migration was executed. Do not treat local source expectations or older database notes as current Aiven evidence. Once TLS is repaired, compare the exact catalog definitions and all referencing FK columns before deciding whether 015 is safe to apply.
