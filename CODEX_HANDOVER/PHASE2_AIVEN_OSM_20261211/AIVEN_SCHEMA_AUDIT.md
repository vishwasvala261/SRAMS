# Aiven Schema Audit — 2026-12-11

## Outcome: NOT PERFORMED — backup gate failed

The Aiven schema audit was intentionally not started because no valid full backup exists. A prior TCP check only established that the expected host/port accepted a connection; it did not authenticate to MySQL or inspect `srams_db`. A prior mysqldump attempt failed with access denied while no password was supplied. The later protected-option-file dump launch was blocked before execution by automatic review.

Therefore this report makes **no claims** about current Aiven schemas, tables, migration history, row counts, indexes, constraints, spatial columns, SRIDs, model compatibility, Pune GIS data or conflicts. Historical/local schema notes are not a substitute for a fresh Aiven read-only audit.

## Required audit after backup

1. Repeat sanitized endpoint identity checks and successfully complete/verify the backup first.
2. Connect with TLS certificate identity validation and the verified CA; confirm `DATABASE()` is exactly `srams_db`, host identity and server version, without logging credentials.
3. Use read-only inspection only: `INFORMATION_SCHEMA`/catalog queries and `SELECT` counts/summaries. Do not invoke app startup, `init_db.py`, `create_all()`, migration helpers, import or backfill commands.
4. Inventory every table, approximate/exact row counts as feasible, engines, defaults/collations, columns, indexes, foreign keys/actions, and spatial column SRIDs.
5. Compare actual schema with source migrations 014, corrected 015, 016 and 017 and the exact model definitions. Classify each object as absent, exact, partial or conflicting; do not infer applied state from filenames.
6. Check relevant referential integrity/orphans and existing OSM staging, corridor, inspection-location and GPS data.
7. Stop on any unexpected or ambiguous state and report exact evidence before DDL.

**Readiness: NO-GO.** Backup integrity and a fresh authenticated read-only Aiven preflight remain prerequisites.
