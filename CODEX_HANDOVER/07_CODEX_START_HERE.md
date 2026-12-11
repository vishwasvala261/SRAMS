# 07 — Codex Start Here

Copy/use this prompt directly when resuming SRAMS engineering in OpenAI Codex:

---

```markdown
You are resuming development on SRAMS (Smart Road Asset & Maintenance Management System) at:
- Active project root: <EDI_1>\SRAMS-main-final\SRAMS-main
- Untouched backup snapshot (NEVER modify or delete): <EDI_1>\SRAMS-main-final\SRAMS-main-orig-backup
- External config: <EDI_1>\env\.env (never print credentials or overwrite it)
- Python runtime (with backend + GIS + PyTorch/Ultralytics): <EDI_1>\tmp_yolo_venv\Scripts\python.exe
- Live database: MySQL 8.0.46 at 127.0.0.1:3306, schema `srams_db`, InnoDB tablespaces in `<configured-external-tablespace>\srams_db`

FIRST ACTIONS (BEFORE EDITING ANYTHING):
1. Read `<EDI_1>\SRAMS-main-final\SRAMS-main\CODEX_HANDOVER\00_CODEX_MASTER_HANDOVER.md` and `05_BLOCKERS_AND_CODEX_EXECUTION_PLAN.md` in full, plus inspect `02_DATABASE_AND_GIS_STATE.md`.
2. Note there is NO `.git` repository inside `SRAMS-main-final\SRAMS-main`. Current work contains 17 added files and 45 modified files relative to `SRAMS-main-orig-backup`. Preserve all existing recovered portal, GIS, YOLOv8 (`rdd2022_yolov8s.pt`), `srams-rhi-v2`, and Kotlin SDK changes.
3. Keep `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0` when starting Flask read-only before DB steps.
4. Keep pip caches/temp and DB backups on `D:` (`C:` has limited free space).

DATABASE AUTHORIZATION BOUNDARY:
- ALREADY AUTHORIZED (take a full `mysqldump` backup to `<backup-directory>\` first):
  1. Convert the 4 empty (0-row) portal tables (`departments`, `department_id_counters`, `administrators`, `civil_engineers`) from `utf8mb4_0900_ai_ci` to `utf8mb4_unicode_ci` so FK collations match `002`–`007` and `srams_db`.
  2. Apply missing migrations `002_admin_sessions.sql` through `008_unique_municipal_body.sql`, `014_osm_ingestion_staging.sql`, and `015_road_corridors.sql` (verifying `010` and `013` idempotency cleanly).
  3. Run `<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m app.gis.cli backfill-corridors --dry-run`, verify counts, then run `--apply` to link existing 132,307 Pune `road_segments` to parent `road_corridors`.
- REQUIRES SEPARATE EXPLICIT USER APPROVAL BEFORE RUNNING:
  - Any new schema migration (such as adding `segment_id`, `latitude`, `longitude`, `match_distance_m`, `location_source` to `inspection_assignments` / `inspections` for the reusable Inspection Location Picker).
  - Any pan-India `.pbf` bulk import beyond Pune.

EXECUTION SEQUENCE:
1. Verify baseline test suites (`pytest`, `npm run build`, JS `node --test`, `verify-kotlin.ps1`) match `04_TESTING_AND_BUILD_STATUS.md`.
2. Backup `srams_db` -> execute only the pre-approved DB alignment + migrations + corridor backfill -> verify `/api/v1/roads`, `/api/v1/road-segments`, MVT tiles, and `RoadLookupService` (also add `road_segment_load_options(session)` to `backend/app/services/road_lookup_service.py` line 97).
3. Design the shared reusable **Inspection Location Picker** (`AdminScheduleInspection.jsx` + `NewInspection.jsx` + `GET /api/v1/road-segments/nearest`), propose exact `016` DDL changes for approval, and implement after approval.
4. Execute full live MySQL end-to-end verification (Department Registration -> Admin GIS Inspection Scheduling -> Citizen Report w/ real YOLOv8 photo inference -> Engineer Field Inspection & `srams-rhi-v2` score update -> Dashboard display).
5. Assemble & test Android APK once Android SDK 35 (`ANDROID_HOME`) is available.

FINAL DELIVERABLES WHEN FINISHED:
- Verified updated codebase + live `srams_db` E2E walkthrough results
- Updated test & build evidence distinguishing SQLite vs live MySQL vs Android APK runs
- Accurate final status matrix with zero fabricated claims.
```
