# 08 — Environment Recovery Report

**Assessment date:** 2026-12-11 (Asia/Kolkata)  
**Scope:** Read-only environment diagnostics and recovery readiness. No service, application, or database changes were made.

## Executive decision

**NO-GO for database migration or corridor backfill.** MySQL is unreachable on the configured TCP endpoint, the Windows service state could not be inspected from this execution environment, and the required backup directory cannot be created here. No database backup exists. Reassess only after connectivity, target identity, backup, and live pre-migration checks are independently verified.

## Confirmed project preservation

- Active project: `<EDI_1>\SRAMS-main-final\SRAMS-main`.
- Untouched baseline: `<EDI_1>\SRAMS-main-final\SRAMS-main-orig-backup`.
- Verified source snapshot: `<EDI_1>\SRAMS-main-final\SRAMS-main-snapshot_20261211_030030` (677 copied files, 677 source files, zero SHA-256 mismatches).
- Active project has no `.git` directory. The existing comparison found 45 modified files, zero deletions, and 15 substantive additions (plus 8 handover docs and 5 pytest-cache files).
- `backend/app/services/road_lookup_service.py` compatibility patch remains present; import names are unique and the query applies `road_segment_load_options(session)`. Python compilation passed during the prior audit. This Phase 0 did not modify application files.

## Task A — MySQL diagnostics

### Commands executed

```powershell
# Read selected connection variables from <EDI_1>\env\.env;
# password value was replaced with <set>/<empty> before output.
# Inspected keys: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD,
# DB_MIGRATION_ENABLED, DB_MIGRATION_HOST/PORT/NAME/USER,
# GIS_MYSQL_DATA_DIRECTORY.

Get-Service -Name '*mysql*' -ErrorAction SilentlyContinue |
  Select-Object Name,DisplayName,Status,StartType
Get-CimInstance Win32_Service -Filter "Name LIKE '%mysql%' OR DisplayName LIKE '%mysql%'"
Get-NetTCPConnection -State Listen -LocalPort 3306 -ErrorAction SilentlyContinue
netstat -ano | Select-String ':3306\s'
Test-NetConnection 127.0.0.1 -Port 3306
Get-Command mysqld,mysqldump,mysql
Get-Content '<MySQL-data-directory>\MySQL Server 8.0\my.ini' |
  Where-Object { $_ -match '^\s*(\[|port\s*=|bind-address\s*=|datadir\s*=|innodb_directories\s*=|innodb_data_home_dir\s*=|log_error\s*=|basedir\s*=)' }
Get-ChildItem '<MySQL-data-directory>\MySQL Server 8.0\Data' -Filter '*.err' -File
Get-ChildItem '<configured-external-tablespace>\srams_db' -Force
```

### Results and evidence

- App config resolves to **`127.0.0.1:3306`, schema `srams_db`, user `srams_app`**. A password is configured; its value was not printed. `DB_MIGRATION_ENABLED=false`.
- MySQL binaries exist at `C:\Program Files\MySQL\MySQL Server 8.0\bin\` (`mysqld.exe`, `mysqldump.exe`, `mysql.exe`).
- `<MySQL-data-directory>\MySQL Server 8.0\my.ini` exists and sets `[client] port=3306`, `[mysql] port=3306`, `[mysqld] port=3306`, `datadir=C:/ProgramData/MySQL/MySQL Server 8.0\Data`, and `innodb_directories="D:/SRAMS_MYSQL_DATA"`. No `bind-address` or explicit `log_error` line was found in the selected settings.
- TCP connectivity to `127.0.0.1:3306` failed (`TcpTestSucceeded=False`). No listener/PID appeared in the `Get-NetTCPConnection` or `netstat` checks. The earlier application status check returned `OperationalError`, MySQL error 2003.
- `Get-Service` failed with “Cannot open Service Control Manager”; `Get-CimInstance` failed because CIM access was unavailable. Thus the installed service name and running/stopped state are **not confirmed**; no service was started or stopped.
- The configured external data directory `<configured-external-tablespace>\srams_db` exists and contains `.ibd` files including `admin_regions.ibd`, `road_segment_sources.ibd`, and `road_segments.ibd`. This confirms tablespace files are present at the configured location, but does not prove a running instance currently owns or can open them.
- The error-log search under the configured MySQL data directory returned no accessible `*.err` file. No log contents were read or found through that search.

### Cause assessment

**Established immediate cause:** no TCP listener was reachable at configured endpoint `127.0.0.1:3306` during this check. This explains error 2003 as a connection failure before authentication or schema inspection.

**Underlying cause remains unresolved.** Possibilities include a stopped/failed MySQL service, a service configured with another option file or port/bind address, a process that failed to start due to data-directory/configuration/permissions issues, or environment restrictions hiding service/process diagnostics. The inspected `my.ini` itself specifies port 3306 and the expected external InnoDB directory. Service/log checks require an authorized environment with adequate Windows diagnostic access.

## Task B — Backup destination

### Commands executed

```powershell
Test-Path -LiteralPath '<backup-directory>'
[System.IO.Directory]::CreateDirectory('<backup-directory>')
```

### Results

- `<backup-directory>` does **not** exist.
- Directory creation failed with `Access to the path '<backup-directory>' is denied.` The directory remains absent.
- The execution filesystem grants writes only to the active project and designated visualization workspace; `<backup-directory>` is outside those writable roots. The current process also received an explicit access-denied result. No alternate destination was attempted.
- Backup readiness: **NOT READY**. No `mysqldump` was run, and no backup file or checksum exists.

When the designated destination is made available by an authorized environment owner, use a protected MySQL option file (not a password command-line argument) and verify target identity before dumping. Example after secure credentials are configured in the protected option file:

```powershell
$dump = '<backup-directory>\srams_db_pre_mig.sql'
& 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe' `
  --defaults-extra-file='D:\SECURE_CONFIG\mysql-backup.cnf' `
  --single-transaction --routines --triggers --events `
  --host=127.0.0.1 --port=3306 --user=BACKUP_USER `
  srams_db --result-file=$dump
if ($LASTEXITCODE -ne 0) { throw "mysqldump failed: $LASTEXITCODE" }
Get-Item -LiteralPath $dump | Select-Object FullName,Length,LastWriteTime
Get-FileHash -LiteralPath $dump -Algorithm SHA256
```

The option-file path and account above are placeholders. The option file must be protected and its values must never be printed. A successful process exit, nonzero file size, and recorded SHA-256 are required; checksum verification should be repeated after copying the dump to its retained backup location.

## Task C — Recovery readiness checklist

All items are gates; do not migrate until all required gates pass:

- [ ] **Connectivity:** Authorized diagnostics confirm the intended MySQL Windows service is running and a listener accepts connections at the configured host/port.
- [ ] **Target identity:** Using a read-only session, confirm server version, `CURRENT_USER()`, `DATABASE()`, schema name, host/port, and expected InnoDB directory. Do not infer identity from a successful TCP handshake alone.
- [ ] **Full backup:** A full `srams_db` dump completes successfully to the designated `<backup-directory>` destination using protected credentials.
- [ ] **Backup integrity:** Record nonzero byte size and SHA-256; re-read/recompute checksum after retention copy.
- [ ] **Restore verification:** Where feasible, restore the dump to a separate temporary schema/instance, never over `srams_db`, then verify tables and representative row counts. Confirm capacity and separate-target identity before restore.
- [ ] **Read-only pre-migration baseline:** Capture current tables, row counts, collations, relevant columns/FKs, `010`/`013` state, and corridor-backfill plan after connectivity is restored.
- [ ] **Migration prerequisites:** Confirm the four specifically authorized portal tables are still empty before their collation alignment; confirm migration files and live schema state; ensure no unrelated writes are in progress.
- [ ] **Authorization boundary:** Keep work limited to the already authorized 002–008, 014, 015 changes, the four approved empty-table collation conversions, and corridor backfill. Any other DDL/import requires separate approval.

## Exact corrective action required

1. Have an authorized Windows operator inspect the MySQL service through Services/administrator diagnostics, identify its configured option file and startup state, and inspect the applicable MySQL error log. Do not start/restart or alter config until separately approved.
2. Resolve the no-listener condition and confirm that the service is using the inspected `my.ini` and intended external data directory.
3. Have the workspace administrator grant this execution environment the specifically required access to `<backup-directory>`, or provide an authorized execution context that can write there. Do not redirect the dump elsewhere.
4. After connectivity and destination access are restored, perform target confirmation, backup, checksum, restore verification where feasible, and a fresh read-only baseline. Only then reassess migration readiness.

## Remaining blockers

1. MySQL service state and exact underlying startup/connectivity cause are unknown due to service-manager/CIM restrictions.
2. No listener at `127.0.0.1:3306`; application reports error 2003.
3. Backup destination is absent and access denied; no database backup exists.
4. Live schema state is based only on the earlier handover and has not been refreshed in this assessment.
5. Migration prerequisite checks cannot be performed until MySQL read-only connectivity is restored.

**Final decision: NO-GO.** Do not execute database migrations or corridor backfill. No environmental or database change was made in this phase.

## Phase 0 continuation — location picker implementation state (2026-12-11)

The consolidated execution prompt authorizes independent application work while keeping live DB operations gated on a verified backup. The following application changes have been made in the active tree:

- Added a shared `src/components/inspections/InspectionLocationPicker.jsx` reusing SRAMS `GISMap`, `MapSearch`, road segment GeoJSON and configured tile provider.
- Added an authenticated `GET /api/v1/road-segments/nearest` endpoint. It uses the existing metric WGS84-to-UTM point/line matcher, enforces staff jurisdiction, and returns no road for out-of-scope or too-distant locations.
- Added server validation in `backend/app/gis/inspection_location.py` to recheck segment activity, department jurisdiction and a maximum 35 m match before assignment/inspection persistence.
- Added nullable segment, WGS84 coordinates, match/source, region and distance fields to assignment and inspection models and data flow. Admin scheduling selects and saves the location; the assigned engineer receives the same fields and can open the saved location read-only. Independent engineer inspections reuse the picker.
- Prepared `backend/migrations/016_inspection_location_fields.sql` as a separate additive migration with segment foreign keys. It is **not** included in the previously approved migration set and has **not** been applied. Applying it requires separate explicit approval after schema review.

### Verification evidence

- Python compilation of modified GIS, route, service, model and validation files passed.
- Focused GIS nearest-road, assignment and inspection tests passed (exit 0).
- Full backend pytest suite completed at 100% with exit 0 after adding the nearest-road test (173 tests in the current suite; no failures reported in pytest's progress output).
- Node frontend suite: 29/29 passed.
- Vite production build: exit 0, 184 modules transformed. Existing esbuild CSS syntax warning remains; build also reports the existing large-chunk advisory.
- These tests use local SQLite/test fixtures. They are not live MySQL, browser-based, or full end-to-end verification.

### Database/environment state remains unchanged

MySQL still has no reachable listener at `127.0.0.1:3306` according to the last diagnostic. The service state remains unconfirmed because service-manager/CIM access was denied. `<backup-directory>` remains absent and directory creation remains denied. No database backup, pre-migration baseline, restore test, migration, corridor dry-run/apply, or live MySQL verification was performed. Decision remains **NO-GO** for every live schema/data modification. A new verified source snapshot is retained separately from the earlier pre-picker snapshot.

Verified post-picker source snapshot: `<EDI_1>\SRAMS-main-final\SRAMS-main-snapshot_picker_final_20261211_032536` — copied source files and SHA-256 validation result recorded below.

Verified post-picker source snapshot: `<EDI_1>\SRAMS-main-final\SRAMS-main-snapshot_picker_final_20261211_032557` — 682 source files copied; 682 snapshot files checked; 0 SHA-256 mismatches.

- Kotlin shared GIS SDK rerun: `powershell -ExecutionPolicy Bypass -File srams-gis\scripts\verify-kotlin.ps1` completed with exit `0` (`BUILD SUCCESSFUL`, four Gradle tasks). Android SDK remains unconfigured, so this verifies JVM SDK tests only; no APK was built.

Latest verified source snapshot after verification updates: `<EDI_1>\SRAMS-main-final\SRAMS-main-snapshot_picker_final_20261211_032700` — file count and hashes are checked by the snapshot command.
