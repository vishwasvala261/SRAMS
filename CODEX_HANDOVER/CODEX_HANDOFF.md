# SRAMS Manual-Pin Continuation Handoff

Updated: 2026-12-11 (Asia/Kolkata)

## Current checkout and safety state

- Active project: `<EDI_1>\SRAMS-main-final\SRAMS-main`.
- No `.git` directory. Do not switch to the sibling checkout.
- Original backup and named snapshots were present and left untouched.
- No Aiven or local MySQL connection was made. No `.env` or CA file was read or modified.
- No migrations, DDL, backfill, GIS imports, or database writes were performed.

## Completed work

1. Source audit documented in `MANUAL_PIN_SOURCE_AUDIT.md`.
2. Approval-gated migration proposal documented in `MANUAL_PIN_MIGRATION_PLAN.md`; draft migration file is `backend/migrations/017_manual_pin_and_actual_gps.sql`.
3. Code now models nullable assignment road IDs and separate actual engineer GPS evidence. Unmatched map pins require explicit confirmation, null road/segment IDs, and backend jurisdiction validation. Matched locations require a real road identifier and active authorized segment. Schema readiness for map assignment writes fails closed if the assignment location columns/nullability are absent.
4. Actual GPS is captured separately, checked for bounds/source/time/accuracy, and gets server-computed discrepancy plus review state. Assigned target coordinates are kept in the existing fields.
5. Admin location correction API path requires a reason and records old/new location state in assignment history. A dedicated correction UI is still missing.
6. `MANUAL_PIN_IMPLEMENTATION_REPORT.md` records changed files, tests, migration state and remaining limitations.

## Verification evidence

- Focused assignment/inspection/manual validator pytest: exit 0.
- Full backend pytest: exit 0; 179 tests collected and completed successfully. SQLite/test fixtures only.
- `npm run build`: exit 0; 184 modules. Existing CSS minifier warning around generated line 7319 and >500 KB bundle warning remain.
- Node frontend suite: exit 0; 29/29 passed. No direct UI render test for picker/GPS changes.
- Kotlin not run (no Kotlin changes). Android APK and browser E2E not run.

## Remaining blockers

- Aiven schema and migration 016 state are unknown in this task because all DB connections were prohibited.
- Migration 017 is a non-idempotent draft that assumes 016 is fully applied. Do not execute it until a read-only schema baseline confirms state, a verified backup/restore plan exists, and separate explicit approval is given.
- Actual mapped inspection GPS fields require migration 017; do not claim production availability before approval/application.
- Dedicated admin location-correction UI and direct picker/GPS browser tests remain.
- Confirm nullable road IDs, existing active-road index, deployed collations, segment FK and check-constraint state against the actual target schema before writing any state-specific migration.

## Exact next actions

1. Reconfirm current path and inspect the modified files; do not revert from backup.
2. Review `MANUAL_PIN_IMPLEMENTATION_REPORT.md` and `MANUAL_PIN_MIGRATION_PLAN.md`.
3. Complete missing code-only tests (especially backend geometry/jurisdiction cases, correction audit flow, and frontend picker/GPS behavior) without connecting to a database.
4. Add a dedicated admin correction UI if that remains in scope.
5. Stop before any database connection or operation unless a new instruction explicitly authorizes read-only inspection; no live writes are currently authorized.

## Standalone resume prompt

Resume in `<EDI_1>\SRAMS-main-final\SRAMS-main`. First verify this checkout, its current files and absence of `.git`; preserve the original backup and snapshots. Read this handoff, `MANUAL_PIN_SOURCE_AUDIT.md`, `MANUAL_PIN_MIGRATION_PLAN.md`, and `MANUAL_PIN_IMPLEMENTATION_REPORT.md`. Continue code-only completion of manual-pin assignments: add missing geometry/service and admin-correction tests, direct frontend tests for explicit unmatched confirmation and engineer GPS capture, and a correction UI if appropriate. Keep assigned target and actual GPS separate. Never use local MySQL or connect to Aiven under this instruction. Do not run migration 016/017, DDL, data writes, backfills or imports. Do not modify `.env`. Report exact commands/results and stop before any live database work.
