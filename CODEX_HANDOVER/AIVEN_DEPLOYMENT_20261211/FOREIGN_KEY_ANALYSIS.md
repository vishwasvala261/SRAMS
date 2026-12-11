# Foreign Key Analysis — 2026-12-11

## Status: NOT INSPECTED / NO REPAIR

The possible duplicate inspection FK names `fk_inspections_assignment_id` and `inspections_ibfk_1` remain historical leads only. No Aiven FK catalog query or orphan check was made because strict TLS validation failed before authentication.

No FK was dropped, added or replaced. No repair SQL was run. Whether either name exists, whether the keys are equivalent, and whether references are orphaned are all **unknown**.

### Required evidence before any repair

After verified TLS connection and read-only schema audit, capture both relationships’ ordered local/referenced columns, referenced table and `ON DELETE`/`ON UPDATE` actions; check orphan counts without returning row contents; then prepare exact repair SQL and impact analysis. If a drop/replacement is needed, stop for explicit user approval as required by the deployment prompt. Retain an already-equivalent FK and avoid adding a duplicate.
