# Aiven Schema Audit — 2026-12-11

## Status: BLOCKED / NOT ATTEMPTED

Strict TLS identity verification failed before MySQL authentication. Per the deployment gate, no schema query was issued. This report does not make claims about live tables, columns, indexes, migration history, row counts, foreign keys, SRIDs, collations, Pune GIS data or model compatibility.

### Required after TLS is fixed

Use a freshly authenticated, TLS identity-verified session to confirm `DATABASE() = srams_db`, server version, current user and nonempty SSL cipher. Then inspect catalog metadata and read-only counts for all tables; inspect the requested table definitions, indexes, spatial SRIDs, migration history, relevant foreign keys and orphan counts. Compare each observed object with exact SQL for 014–017 and current ORM models. Record absent/exact/partial/conflicting/unknown individually.

### Safety facts

- The local backup passed size/hash/dump-completion checks; restore test remains pending.
- No `INFORMATION_SCHEMA` or application data query was made during this phase.
- No `init_db.py`, `create_all()`, migration helper, OSM import or corridor backfill ran.
- Migration state remains **unknown**; do not infer it from local migration filenames or historic reports.
