# Manual Pin Source Audit

Audit date: 2026-12-11 (Asia/Kolkata)

## Scope and checkout

- Active checkout: `<EDI_1>\SRAMS-main-final\SRAMS-main` (confirmed as the current directory).
- The active checkout exists and has no `.git` directory.
- The untouched backup and both named snapshots exist. No snapshot or backup was modified.
- This audit used source files only. No database connection was made.
- `CODEX_HANDOVER/00_CODEX_MASTER_HANDOVER.md` and `07_CODEX_START_HERE.md` describe an older local MySQL state and refer to migrations through 015. Treat those database statements as historical; the current task forbids all database connections.

## Actual implementation state

Migration 016 adds nullable location fields to both `inspection_assignments` and `inspections`: `road_segment_id`, `latitude`, `longitude`, `location_match_status`, `location_source`, `admin_region_id`, `admin_region_name`, and `match_distance_m`. It adds segment foreign keys and indexes. It does not alter road-ID nullability and does not provide engineer actual-location accuracy, capture-time, discrepancy, or review-state fields.

`InspectionAssignment` maps `road_id` and `normalized_road_id` as non-null. `Inspection` maps `road_id` as nullable. `InspectionAssignment.active_road_key` is nullable and uniquely constrained; this is the existing active matched-road duplicate guard. The migration 007 DDL has the same non-null assignment road IDs and unique `active_road_key` key. There is no assignment FK on `road_id` or `normalized_road_id`; assignment identity is service-enforced.

The assignment payload validator requires a road ID for create, and location validation rejects coordinates without a segment. Its accepted match states and source values currently include lower-case `matched`, `manual_confirmed`, `unmatched` and `map_pin`, `road_segment`; however these are not yet a coherent assignment contract.

`validate_inspection_location` only supports a matched active segment. It checks department GIS scope, segment active status, requested road identity, and point-to-line distance (35 m default), and resolves a region from the segment hierarchy. It rejects a manual pin without a segment. No backend manual-pin jurisdiction check exists.

The admin picker currently only enables confirmation for a segment-backed selection. The unmatched click path sets an empty road ID and null segment, but cannot be confirmed. Admin scheduling still sends `form.roadId.trim()`, so the UI and API require a road ID. The engineer flow uses the assignment fields as its displayed location and has no separate actual inspection GPS record in the inspected model. Assignment history exists for admin correction and stores old/new JSON, actor, action and time; reason handling exists for administrative corrections.

## Constraints and compatibility risks

- Assignment road IDs are `NOT NULL` in migration 007 and ORM; making only the ORM nullable would fail against the current schema.
- `active_road_key` is a nullable unique key. MySQL permits multiple NULL values, which can preserve matched uniqueness and allow multiple unmatched rows when service logic assigns NULL for unmatched rows.
- `normalized_road_id` has a normal non-unique lookup index. No generated key was found.
- `road_segment_id` in migration 016 references `road_segments.segment_id` with `ON DELETE SET NULL`; this is appropriate only if match state is also made consistent when a segment is deleted. No such synchronization is currently present.
- Existing rows must be preserved. Migration must not rewrite matched IDs or silently classify legacy records as `UNMATCHED` without coordinates and an explicit source.
- The current `inspection_assignments` road label fields (`road_name`, `location`) are non-null. A manual pin needs explicit, honest labels that do not imply a known road, or a separate nullable/display-label schema decision.
- Aiven/live schema was not inspected under this prompt. Actual constraint names and deployed schema state remain unknown.

## Existing relevant tests

`backend/tests/test_assignment_integration_api.py` covers assignment creation, normalized IDs, duplicate active road protection, completion and history flows. `backend/tests/test_inspection_api.py` covers inspection workflows. GIS location validation is exercised indirectly in GIS and assignment tests; no dedicated manual-pin test coverage was found. Frontend tests exist for shared GIS components, but no dedicated `InspectionLocationPicker` manual-pin suite was found.

## Exact files requiring changes

- `backend/app/models/assignment.py`
- `backend/app/models/inspection.py`
- `backend/app/utils/validators.py`
- `backend/app/gis/inspection_location.py`
- `backend/app/services/assignment_service.py`
- `backend/app/services/inspection_service.py`
- `backend/migrations/016_inspection_location_fields.sql` or a subsequent migration draft (decision documented separately)
- `src/components/inspections/InspectionLocationPicker.jsx`
- `src/pages/admin/AdminScheduleInspection.jsx`
- `src/pages/engineer/NewInspection.jsx`
- Relevant backend and frontend tests

No implementation changes were made during this source-audit phase.
