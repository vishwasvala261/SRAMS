# Manual Pin and Actual GPS Implementation Report

Date: 2026-12-11 (Asia/Kolkata)

## A. Source audit

The active checkout is `<EDI_1>\SRAMS-main-final\SRAMS-main`; it exists and has no `.git` directory. The original backup and two named snapshots were present and untouched. Source details are recorded in [MANUAL_PIN_SOURCE_AUDIT.md](MANUAL_PIN_SOURCE_AUDIT.md).

Migration 007 and the assignment ORM originally required `road_id` and `normalized_road_id`. The unique nullable `active_road_key` is the duplicate-active-road guard. Migration 016 adds target-location coordinates and segment metadata but does not relax those two non-null columns and does not add engineer actual-GPS evidence. No database was inspected during this work.

## B. Files changed

- `backend/app/models/assignment.py`: road and normalized road IDs are nullable to represent an unmatched assignment without an invented identifier.
- `backend/app/models/inspection.py`: added distinct actual GPS, accuracy, capture time/source, assigned-to-actual distance, and review status fields. Existing `latitude`/`longitude` continue to represent the assigned target.
- `backend/app/utils/validators.py`: assignment location validation accepts explicit manual-pin state with null road/segment IDs; added actual GPS bounds, accuracy, timestamp and source validation; final inspection validation can permit no road ID only for a server-confirmed scheduled unmatched assignment.
- `backend/app/gis/inspection_location.py`: added jurisdiction-polygon validation for manual pins; road-linked validation now requires a genuine road identifier and no longer treats a segment UUID as a road ID.
- `backend/app/services/assignment_service.py`: fail-closed schema readiness check for map assignment writes; null road key handling; assignment creation audit includes target and confirmation state; admin location correction requires a reason and records old/new fields.
- `backend/app/services/inspection_service.py`: serializes actual-location evidence, computes haversine discrepancy, and assigns `LOW_ACCURACY`, `REVIEW_REQUIRED`, `WITHIN_THRESHOLD`, or `UNVERIFIED` without marking any state as verified.
- `src/components/inspections/InspectionLocationPicker.jsx`: supports explicit unmatched-pin confirmation; permits manual pin when road matching is unavailable; prevents engineers changing assigned targets via search or map.
- `src/pages/admin/AdminScheduleInspection.jsx`: sends null road ID for explicitly confirmed manual pins and labels the selection as unmatched.
- `src/pages/engineer/NewInspection.jsx`: displays scheduled unmatched target as a manual pin and adds separate device GPS capture for actual location.
- `src/components/engineer/inspections/inspectionOptions.js`: maps actual GPS fields and allows an empty road ID only for scheduled unmatched assignments.
- `backend/migrations/017_manual_pin_and_actual_gps.sql`: draft DDL for nullable assignment road IDs and separate actual-location fields. Not executed.
- `backend/tests/test_manual_assignment_location.py`: six validator tests for manual pins and actual GPS.
- `CODEX_HANDOVER/MANUAL_PIN_SOURCE_AUDIT.md`, `MANUAL_PIN_MIGRATION_PLAN.md`: source findings and approval-gated schema plan.

## C. Schema design

`MATCHED` assignments retain real road and segment IDs, WGS84 coordinates, source and server-verified jurisdiction. `UNMATCHED` assignments require explicit admin confirmation, `MANUAL_PIN`, valid coordinates, null road and segment IDs, and jurisdiction resolution against an active verified administrative region. The service stores a null active key for an unmatched assignment. The existing unique nullable active-road key remains the matched-road duplicate guard; multiple NULL keys are allowed by MySQL semantics.

Assignment target coordinates remain in the existing 016 fields. Actual engineer GPS uses separate 017 fields. Discrepancy is calculated server-side using haversine distance. GPS accuracy defaults to the existing 50 m setting; discrepancy review defaults to 100 m via `SRAMS_LOCATION_DISCREPANCY_REVIEW_M`. Both need product review before activation. Low-accuracy or absent GPS does not become verified.

Admin correction history is append-only and records actor, time, previous/new values and reason. The API correction path is implemented; a dedicated correction UI and full end-to-end correction test remain.

## D. Migration plan and approval

Draft migration: `backend/migrations/017_manual_pin_and_actual_gps.sql`. It assumes 016 is fully applied. It modifies the nullability of assignment `road_id` and `normalized_road_id`, retains the current unique active-road key, and adds seven actual-GPS/discrepancy columns to `inspections`. It is not idempotent and must not be blindly rerun. If 016 is absent or partial, stop and prepare a state-specific plan after a read-only baseline.

Preconditions include explicit target confirmation, a full verified backup and restore test where feasible, read-only schema/row/index/FK baseline, confirmation of 016 state, DDL review, and separate explicit approval. Rollback after unmatched rows exist cannot safely restore `NOT NULL` without resolving each location to a genuine road; no fake IDs may be introduced.

**Migration approval: PENDING. Migration execution: NONE.**

## E. Test results

- Focused: `<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest tests\test_manual_assignment_location.py tests\test_assignment_integration_api.py tests\test_inspection_api.py -q -W ignore::DeprecationWarning` — exit 0; passed (pytest quiet progress completed; six new validator tests included).
- Full backend: `<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q -W ignore::DeprecationWarning` — exit 0; all 179 collected tests passed; zero skips reported. Tests use the project’s local test database fixtures, not Aiven.
- Frontend build: `npm run build` — exit 0; Vite transformed 184 modules. Existing CSS minifier warning at generated CSS line 7319 and large-chunk warning remain.
- Frontend tests: `node --test srams-gis\tests\contracts.test.mjs srams-gis\tests\core.test.mjs srams-gis\tests\react.test.mjs tests\roadSearch.test.mjs src\__tests__\gisFrontend.test.mjs` — exit 0; 29/29 passed. These do not directly render-test the updated picker or GPS UI.
- Kotlin verification: not run; no Kotlin files changed.
- Android APK: not built; not in scope and Android SDK availability was not rechecked.
- Browser E2E: not run.

## F. Completion assessment

**PARTIALLY IMPLEMENTED — CODE BLOCKERS REMAIN**

The local code and migration draft now represent road-linked and manual-pin assignments without fabricated road IDs, validate manual pins server-side against authorized verified region geometry, and keep engineer actual GPS separate from the assigned target. The Aiven schema was not inspected, migration 016/017 deployment state is unknown, and the new mapped fields require approved schema changes before live activation. A dedicated admin location-correction UI, direct picker/GPS browser tests, database compatibility checks for the added inspection fields, and migration-state-specific DDL remain outstanding.

## G. Database confirmation

- Aiven was not modified.
- No database connection was made (Aiven or local MySQL).
- No migration or DDL was executed.
- No database rows were written.
- No GIS import or corridor backfill was executed.
- `.env` and CA certificate were not modified or read for this task.
