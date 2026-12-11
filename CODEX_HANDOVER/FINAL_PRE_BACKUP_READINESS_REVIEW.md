# SRAMS Final Pre-Backup Readiness Review

Date: 2026-12-11 (Asia/Kolkata)

## Scope and outcome

This was a source and local-filesystem review only. No MySQL/Aiven connection was opened, no SQL was executed, and no backup, restore, migration, test, or source/migration edit was performed. The backup directory remains empty.

**Decision:** The standalone backup command is technically ready for use after a separately authorized backup and a fresh identity/path preflight. The application is **not ready for migration or backfill**: migration 014/015/016/017 states have not been freshly inspected; 016 and 017 are explicitly outside the previously approved set; startup has a direct schema-mutating entry point that bypasses `SRAMS_AUTO_SCHEMA_BOOTSTRAP=0`; and the approved migration set and its preconditions require live read-only checks after backup authorization. No database operation is authorized by this review.

## Files and code paths reviewed

- `backend/migrations/014_osm_ingestion_staging.sql`
- `backend/migrations/015_road_corridors.sql`
- `backend/migrations/016_inspection_location_fields.sql`
- `backend/migrations/017_manual_pin_and_actual_gps.sql`
- `backend/migrations/007_inspection_assignments.sql`
- `backend/app/models/gis.py`, `backend/app/models/assignment.py`, `backend/app/models/inspection.py`
- `backend/init_db.py`, `backend/run.py`, `backend/app/__init__.py`, `backend/app/gis/cli.py`
- `CODEX_HANDOVER/AIVEN_BACKUP_EXECUTION_PLAN.md`
- Local `mysqldump --no-defaults --help` output and filesystem presence of the CA, backup folder, and preserved draft copies.

## Migration source review

### 014 — OSM staging tables

Creates `osm_ingestion_batches`, `osm_ingestion_cells`, and `osm_staged_ways` with `CREATE TABLE IF NOT EXISTS`. The script is additive, but `IF NOT EXISTS` does not validate or repair a pre-existing partial/mismatched definition. It has no foreign keys to the live road tables. Its header calls it “Migration 008,” an inaccurate comment that should be corrected in a future source-edit task. Do not infer application status from this SQL file alone.

### 015 — corridor and segment relationship

The six `road_corridors` foreign keys reference `admin_regions.region_id`: `region_id`, `country_region_id`, `state_region_id`, `district_region_id`, `subdistrict_region_id`, and `municipality_region_id`. Each uses `ON DELETE SET NULL ON UPDATE CASCADE`. The ORM declares the corresponding named constraints and actions.

The new parent table has `road_id VARCHAR(36)` under `utf8mb4_0900_ai_ci`; `road_segments.road_id` is nullable `VARCHAR(36)` with the same collation and references `road_corridors.road_id` using `fk_road_segments_road_corridor`, also with `SET NULL` / `CASCADE`. The ORM uses MySQL `VARCHAR(36)` with the same collation variant and matching constraint name/actions. This aligns with the previously recorded Aiven `admin_regions.region_id` collation, but this turn did not verify the live schema.

The migration guards column, index, and FK additions by name. `CREATE TABLE IF NOT EXISTS` does not repair an existing table, and name-only checks do not establish that an existing column, index, or FK has the correct definition. Before execution, compare actual definitions, types, collations, and FK targets/actions. Any partial or name-colliding state is a stop condition; do not blindly rerun.

### 007 — duplicate inspection assignment FK

The SQL checks the relationship in `KEY_COLUMN_USAGE` plus `REFERENTIAL_CONSTRAINTS`, matching local `inspections.assignment_id`, referenced `inspection_assignments.assignment_id`, and `SET NULL` / `CASCADE`. It avoids adding a second FK when an equivalent relationship exists, regardless of its name. A relationship on those columns with different actions is not equivalent and the script would attempt to add the expected FK; therefore a fresh preflight must stop on any conflicting relationship rather than relying on this check to repair it.

`init_db.py` has a separate runtime helper that inspects the FK definition, skips an equivalent constraint, raises when an incompatible FK already involves `assignment_id`, and adds the named FK only when none exists. The ORM names the matching FK `fk_inspections_assignment_id` with matching actions. This source review does not establish what is currently present on Aiven.

### 016 and 017 — location schema gates

Both files exist as `016_inspection_location_fields.sql` and `017_manual_pin_and_actual_gps.sql` (not the initially assumed filenames). They are **not part of the prior live-DB authorization** and require separate explicit approval.

016 consists of two multi-action `ALTER TABLE` statements. It adds eight location fields, an index, and a road-segment FK to each of `inspection_assignments` and `inspections`. MySQL DDL can leave the first table fully changed while the second fails. Gate: proceed only if all target fields/indexes/FKs are absent, or recognize a fully applied exact target state and skip; any partial or conflicting state requires a reviewed repair plan.

017 is marked draft-only. It first makes assignment `road_id` and `normalized_road_id` nullable, then adds seven actual-GPS fields to `inspections`. These are separate DDL statements, so partial completion is possible. Gate: require 016 fully applied and verified, then require the exact initial state (both columns non-nullable and all seven GPS columns absent) or exact fully applied state; any mixed state is a stop. Keep `uq_assignments_active_road_key`; multiple NULL values in a MySQL unique index allow unmatched assignments without a fabricated road key.

## Startup bootstrap safety

`backend/run.py` defaults `SRAMS_AUTO_SCHEMA_BOOTSTRAP` to `1`; values `0`, `false`, or `no` skip its import-time call to `ensure_mysql_database_and_tables()`. Thus the flag must be explicitly set to a disabling value before using this entry point.

**Critical bypass:** `backend/init_db.py` calls `ensure_mysql_database_and_tables()` from its direct `main()` path without checking `SRAMS_AUTO_SCHEMA_BOOTSTRAP`. That function runs `Database.create_all()` and incremental migrations; for MySQL it can also issue `CREATE DATABASE IF NOT EXISTS`. Running `python init_db.py` is therefore schema-mutating even when the environment flag is `0`.

`backend/app/__init__.py` constructs a `Database` object but does not itself call `create_all` in the inspected factory code. `backend/app/gis/cli.py status` explicitly calls `db.create_all()`, so it is also not a read-only status command. Avoid `init_db.py` and `app.gis.cli status` during read-only inspection. `migrate-mysql` and importer commands are explicitly mutating operations. The reviewed Flask factory is not evidence that every other executable path is safe.

## Backup review

Local checks: `<backup-directory>` exists and currently contains zero files; `<EDI_1>\certificates\ca.pem` exists. This turn did not test directory writability. Local client is `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe`; installed version was previously recorded as 8.0.46. Local help confirms support for the required TLS, password prompt, result-file, transaction, routines, events, triggers, no-tablespaces, GTID, and character-set options.

The reviewed target is Aiven host `mysql-22f1fd88-srams.b.aivencloud.com`, port `28296`, schema `srams_db`, user `avnadmin`; TLS uses `VERIFY_IDENTITY` and the CA path above. The password option is bare `--password`, which prompts interactively. The command targets one schema without `--databases`, avoiding a hardcoded `USE srams_db` in the dump. `--result-file` avoids PowerShell text redirection. It checks output-name collision and native exit status. The command below adds an explicit directory/client preflight to the existing plan; it has **not** been run.

```powershell
$ErrorActionPreference = 'Stop'
$dump = 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe'
$ca = '<EDI_1>\certificates\ca.pem'
$outDir = '<backup-directory>'
if (-not (Test-Path -LiteralPath $dump -PathType Leaf)) { throw "mysqldump not found: $dump" }
if (-not (Test-Path -LiteralPath $ca -PathType Leaf)) { throw "Aiven CA not found: $ca" }
if (-not (Test-Path -LiteralPath $outDir -PathType Container)) { throw "Backup directory missing: $outDir" }
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$backupFile = Join-Path $outDir "srams_db_aiven_$stamp.sql"
if (Test-Path -LiteralPath $backupFile) { throw "Backup target already exists: $backupFile" }
& $dump --no-defaults `
  --host=mysql-22f1fd88-srams.b.aivencloud.com --port=28296 --user=avnadmin --password `
  --ssl-mode=VERIFY_IDENTITY --ssl-ca=$ca `
  --single-transaction --quick --routines --events --triggers --no-tablespaces `
  --set-gtid-purged=OFF --hex-blob --default-character-set=utf8mb4 `
  --result-file="$backupFile" srams_db
if ($LASTEXITCODE -ne 0) { throw "mysqldump failed with exit code $LASTEXITCODE; inspect/remove incomplete output only after review: $backupFile" }
$item = Get-Item -LiteralPath $backupFile
if ($item.Length -le 0) { throw "Backup file is empty: $backupFile" }
$hash = Get-FileHash -LiteralPath $backupFile -Algorithm SHA256
[pscustomobject]@{ Path=$item.FullName; Bytes=$item.Length; SHA256=$hash.Hash; LastWriteTime=$item.LastWriteTime }
```

This is a preparation command only. Before later execution, separately authorize the backup, re-confirm the active endpoint/schema/user without printing secrets, and confirm free space. A zero exit code plus nonempty file and recorded SHA-256 are required; checksum alone does not prove restorable contents.

### Restore must be isolated

The plan correctly forbids restoring into `srams_db`, but a later restore runbook must make that an enforced precondition. Use a newly named temporary schema, verify that it does not exist, explicitly pass that schema as the restore client database, and use the same TLS identity/CA and protected interactive credential path. Before restore, scan the dump for schema-creation or source-schema selection statements and stop if found. After restore, verify object definitions and row counts against the dump/source snapshot. Do not use `--force`, `--database=srams_db`, or an unqualified restore client. Drop the temporary schema only after separate approval. The current plan describes isolation but does not yet provide a fully defensive restore command; restore readiness is therefore **not established**.

## Preserved source copies and remaining gates

The following original/pre-change files are present in `CODEX_HANDOVER/migration_drafts/`: `015_road_corridors.sql.original`, `007_inspection_assignments.sql.original`, `gis.py.before_015_collation_fix`, `init_db.py.before_015_collation_fix`, `assignment.py.before_016_017_type_alignment`, `inspection.py.before_016_017_type_alignment`, `staging.py.before_014_type_alignment`, and `test_road_corridors.py.before_015_collation_fix`. Presence was checked; no restore/overwrite was performed.

Before migrations/backfill can be considered:

1. Obtain separate authorization for creating the backup; perform target/path/free-space preflight, then create and verify the full backup artifact.
2. Obtain separate authorization for any isolated restore test/schema creation and cleanup. Do not restore to `srams_db`.
3. After backup, run only explicitly authorized, fresh read-only schema/data preflight against the confirmed Aiven target. Do not rely on old audit results.
4. Review actual partial states and exact definitions before any DDL. Preserve stop conditions for mismatched collation, FK, index, or partial migration states.
5. Treat 016 and 017 as separately gated and unapproved. The previously authorized set does not include them.
6. Prevent automatic schema mutation: explicitly disable the Flask bootstrap and do not invoke direct `init_db.py` or `app.gis.cli status`; address this bypass in a separately reviewed code change before relying on the flag as a global guard.
7. Run corridor backfill only after 015 is fully verified and after a fresh dry-run review and explicit authorization for the data write.

**Final status:** Backup command review = **READY FOR SEPARATELY AUTHORIZED BACKUP after fresh preflight**. Restore verification = **NOT READY** (defensive isolated restore runbook and separate approval required). Database migration/backfill = **NO-GO**. No DB work was done for this review.
