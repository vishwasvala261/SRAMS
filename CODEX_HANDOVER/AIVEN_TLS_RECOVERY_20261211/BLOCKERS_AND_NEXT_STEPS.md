# Blockers and Next Steps — 2026-12-11

## Verified state

- Backup integrity passed; restore verification remains pending.
- Aiven authentication succeeded over strict TLS; expected database/user/server verified.
- Fresh read-only schema audit completed.
- All objects for migrations 014–017 are absent; no partial state found.
- Two identical assignment FKs exist and orphan count is zero.
- No DDL/DML/migration/import/backfill ran.

## Approval gates

1. Review the schema audit, collation analysis, migration readiness, and proposed duplicate-FK SQL.
2. Obtain explicit approval for dropping `inspections_ibfk_1`; do not infer authorization from migration review.
3. Review/approve database migrations before any write. Migration 016’s own header requires separate approval; 017 is explicitly draft-only and depends on fully applied 016.
4. Before applying anything, reverify backup hash and all object preconditions. Execute and verify one migration at a time; stop on any changed or partial state.
5. Do not run OSM imports or corridor backfill as part of schema migration.

No source/env/db change beyond the runtime TLS config and focused tests occurred. Prior original source copies are retained in this directory's `pre_change_sources/`.
