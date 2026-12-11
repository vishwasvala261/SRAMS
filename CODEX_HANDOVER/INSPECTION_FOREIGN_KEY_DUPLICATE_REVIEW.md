# Duplicate `inspections.assignment_id` Foreign Key Review

Date: 2026-12-11. Source review only; no database connection or DDL was performed.

## Findings and likely cause

The Aiven audit found two equivalent constraints on `inspections.assignment_id`:

- `fk_inspections_assignment_id`
- `inspections_ibfk_1`

Both point to `inspection_assignments.assignment_id` with `ON DELETE SET NULL ON UPDATE CASCADE`. Migration 006 creates `inspections` without `assignment_id`; migration 007 later adds it and adds the explicitly named FK. The `Inspection` ORM originally declared an unnamed SQLAlchemy FK, which MySQL names automatically (observed name: `inspections_ibfk_1`). `backend/init_db.py` then checked only whether the name `fk_inspections_assignment_id` existed and added it even when the equivalent ORM-created constraint already existed. Migration 007 used the same name-only check, so it also could add a redundant FK on such a schema. This source path explains the pair; the lack of a migration ledger means the exact historical execution sequence cannot be proven.

## Constraint to retain

Retain `fk_inspections_assignment_id`: it is the migration's explicit name and the name used by the application schema helper. Remove `inspections_ibfk_1` only after fresh preflight confirms it is still the redundant equivalent. Both constraints enforce the same relationship and actions, so removing only the duplicate changes no row values and leaves FK enforcement continuously present through the retained constraint.

No application query or service refers to the auto-generated constraint name. ORM metadata now names its FK `fk_inspections_assignment_id`; migration 007 now checks the FK relationship definition rather than only the explicit name; `init_db.py` now skips an equivalent existing relationship and fails closed on an incompatible relationship instead of adding another FK.

## Prepared repair procedure (not executed)

**Preflight.** Run read-only queries against the chosen schema and assert exactly two constraints currently exist on this relationship, both with the expected local/referenced columns and actions. Also verify parent/child column type and collation match, and check for orphan rows:

```sql
SELECT k.CONSTRAINT_NAME, k.COLUMN_NAME, k.REFERENCED_TABLE_NAME,
       k.REFERENCED_COLUMN_NAME, r.DELETE_RULE, r.UPDATE_RULE
FROM information_schema.KEY_COLUMN_USAGE AS k
JOIN information_schema.REFERENTIAL_CONSTRAINTS AS r
  ON r.CONSTRAINT_SCHEMA = k.CONSTRAINT_SCHEMA
 AND r.TABLE_NAME = k.TABLE_NAME
 AND r.CONSTRAINT_NAME = k.CONSTRAINT_NAME
WHERE k.TABLE_SCHEMA = DATABASE()
  AND k.TABLE_NAME = 'inspections'
  AND k.COLUMN_NAME = 'assignment_id'
  AND k.REFERENCED_TABLE_NAME = 'inspection_assignments';

SELECT COUNT(*) AS orphan_assignment_refs
FROM inspections AS i
LEFT JOIN inspection_assignments AS a ON a.assignment_id = i.assignment_id
WHERE i.assignment_id IS NOT NULL AND a.assignment_id IS NULL;
```

Stop if the first query does not show both named constraints with exactly the stated reference/actions, if any additional FK uses `assignment_id`, or if the orphan count is nonzero. Compare `SHOW CREATE TABLE inspections` and `SHOW CREATE TABLE inspection_assignments` with the current application contract.

**Repair SQL, only after a separately authorized deployment window and verified backup:**

```sql
ALTER TABLE inspections DROP FOREIGN KEY inspections_ibfk_1;
```

This does not delete/update inspection rows. The retained named FK continues to enforce the relationship.

**Postflight.** Rerun the first query and confirm exactly one row remains, named `fk_inspections_assignment_id`, with `SET NULL`/`CASCADE`; rerun the orphan count and require zero. Recheck the ORM/application's assignment-linked inspection flow only after schema approval.

This cleanup is independent of migration 015 and is not bundled into it. No FK has been dropped.
