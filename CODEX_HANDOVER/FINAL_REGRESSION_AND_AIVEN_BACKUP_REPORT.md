# SRAMS Final Regression and Aiven Backup Preflight Report

Date: 2026-12-11 (Asia/Kolkata)

## 1. Backend regression

Command run from `backend/`, with `TEMP` and `TMP` set to `<EDI_1>\tmp_pytest_temp`:

```powershell
& '<EDI_1>\tmp_yolo_venv\Scripts\python.exe' -m pytest -q -W ignore::DeprecationWarning
```

Result: **190 passed, 0 failed, 0 skipped** (exit code 0). A separate collection-only pass counted 190 tests. This run included the new bootstrap safety tests. No failure was observed, so there are no regression failures to attribute. The tests used their configured temporary SQLite fixtures; no Aiven or local MySQL connection was attempted.

## 2. Fresh backup preflight

| Check | Result |
| --- | --- |
| Configured active host/port/database/user match `mysql-22f1fd88-srams.b.aivencloud.com:28296`, `srams_db`, `avnadmin` | **PASS**, checked from the configuration loader without printing credentials or opening a connection |
| Configured CA path matches `<EDI_1>\certificates\ca.pem` | **PASS** |
| CA certificate file exists | **PASS** |
| `mysqldump.exe` exists at `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe` | **PASS**, version 8.0.46 |
| Required dump-client options supported | **PASS** for TLS mode/CA, interactive password, result file, transaction/quick, routines, events, triggers, no-tablespaces, GTID, hex-blob, and character-set options |
| `<backup-directory>` exists | **PASS** |
| D: free space | **281,340,903,424 bytes** at preflight time |
| Unique write probe | **NOT VERIFIED**. The tool safety layer rejected the create-and-remove probe command before execution. No probe file was created. I did not try another method to bypass that rejection. |
| Timestamped output name | `<backup-directory>\srams_db_aiven_20261211_064834.sql`; did not exist at preflight time |

The application loader passes the CA certificate to the Python MySQL driver. The reviewed dump command independently requests `--ssl-mode=VERIFY_IDENTITY` and `--ssl-ca`; this is the TLS identity-verification requirement for the backup operation. No TLS handshake was attempted in this preflight.

## 3. Backup command prepared, not executed

The backup directory and target filename must be checked again immediately before execution. Since the write probe could not be verified, recheck destination write access in the approved execution environment before starting the dump. Do not proceed if that check fails.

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
if ($LASTEXITCODE -ne 0) { throw "mysqldump failed with exit code $LASTEXITCODE; preserve the incomplete artifact for inspection: $backupFile" }
$item = Get-Item -LiteralPath $backupFile
if ($item.Length -le 0) { throw "Backup file is empty: $backupFile" }
$hash = Get-FileHash -LiteralPath $backupFile -Algorithm SHA256
[pscustomobject]@{ Path=$item.FullName; Bytes=$item.Length; SHA256=$hash.Hash; LastWriteTime=$item.LastWriteTime }
```

The command uses an interactive password prompt, `--result-file` (no PowerShell text redirection), a timestamped non-overwriting filename, native exit-code checking, nonzero-size verification, and SHA-256 calculation. On failure, preserve the partial file; do not delete it or retry to the same path.

**Explicit backup authorization is still required. The backup was not run.** No output artifact, size, timestamp, or checksum exists to record yet.

## 4. Separate restore runbook (pending approval)

Restore verification is **PENDING**. It is not part of this task. Obtain separate explicit approval for temporary schema creation and later cleanup before starting.

1. Choose a unique restore schema name that is clearly temporary and is not `srams_db`. Connect with TLS identity verification and the CA, using an interactive/protected credential prompt. Confirm the resolved target host, port, and schema name without printing secrets.
2. Check that the temporary schema does not already exist. Stop if it exists; never reuse or drop an existing schema to make room.
3. Scan the dump before restore and reject it if it contains schema creation/selection statements such as `CREATE DATABASE`, `CREATE SCHEMA`, or `USE srams_db`. Also review any executable statements that could escape the selected schema. Do not restore if the scan is ambiguous.
4. Use a reviewed restore invocation that explicitly selects only the unique temporary schema as the client database. Do not pass `srams_db` as the target, do not use `--force`, and do not execute an unqualified restore.
5. Verify restored tables, columns, indexes, constraints, and row counts against the backup/source evidence. Record results while the temporary schema remains isolated.
6. Keep the temporary schema until verification is reviewed. Its cleanup is a separate destructive operation and requires separate explicit approval.

No restore was attempted and no temporary schema was created.

## 5. Database safety status

- No migrations 014–017 were run.
- No DDL or DML was executed against Aiven or local MySQL.
- No corridor backfill, OSM import, or application startup against Aiven occurred.
- `.env`, application source, and migration SQL were not modified in this task.
- The only filesystem mutation outside this report was the pytest temporary data on D:; the attempted backup-directory probe command was rejected before execution.

**Checkpoint:** Regression = **PASS (190/190)**. Backup preflight = **PARTIAL** (endpoint, CA, client, capacity, and filename verified; directory write probe unverified). Backup = **NOT RUN; explicit user authorization required**. Restore verification = **PENDING separate approval**.
