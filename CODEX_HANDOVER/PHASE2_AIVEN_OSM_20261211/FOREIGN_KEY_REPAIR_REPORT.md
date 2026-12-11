# Foreign Key Review and Repair — 2026-12-11

## Outcome: NOT INSPECTED OR REPAIRED

No fresh Aiven foreign-key catalog inspection, orphan check, SQL repair or DDL was performed in this phase. The database backup gate failed, so the required before-state evidence does not exist.

The handover has identified a possible duplicate relationship involving `inspections.assignment_id` and `inspection_assignments.assignment_id`. That is a **preflight hypothesis**, not a verified live Aiven condition. Do not drop a constraint by name or apply a repair based only on historical notes.

## Safe repair gate

After a successful verified backup and fresh read-only schema audit:

1. Enumerate every FK touching the relevant columns, recording constraint name, ordered local/referenced columns, referenced table, `ON DELETE`, and `ON UPDATE`.
2. Check orphaned non-null `inspections.assignment_id` values.
3. Compare actual relationships to the intended `SET NULL` / `CASCADE` contract.
4. If an equivalent relationship already exists, retain it and do not add a duplicate.
5. If any relationship is incompatible, ambiguously named, or orphan data exists, stop and prepare an exact before/after plan for explicit approval. Do not remove or replace anything yet.
6. Only perform a repair after the relevant approval gate, and verify catalog state immediately afterward.

**Status:** no FK change; no database write. **Deployment: NO-GO** until the backup and audit gates pass.
