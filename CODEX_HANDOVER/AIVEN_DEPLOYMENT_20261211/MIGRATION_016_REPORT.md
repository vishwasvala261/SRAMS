# Migration 016 — 2026-12-11

**Status: NOT INSPECTED LIVE; NOT EXECUTED.**

No location columns, indexes or road-segment foreign keys were inspected or added on Aiven. The migration’s multi-action ALTER statements may partially apply, so after TLS recovery first check every expected field and constraint on both assignment and inspection tables. No blind rerun is safe if the state is partial.

Current live status: **unknown**. No database DDL/DML was executed.
