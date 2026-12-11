# Migration 014 — 2026-12-11

**Status: NOT INSPECTED LIVE; NOT EXECUTED.**

The verified local dump passed integrity checks. Aiven TLS certificate validation then failed before authentication, so no fresh table/partial-state inspection was possible. No staging table or index was created or altered, and no OSM rows were imported.

After connection is repaired, inspect `osm_ingestion_batches`, `osm_ingestion_cells`, and `osm_staged_ways` individually. Apply only absent objects if the full state matches the migration and prerequisites. Verify each table/index after DDL. Current live status: **unknown**.
