# Aiven Backup Execution Plan

Date: 2026-12-11. **Preparation only. No backup was created and no database write was performed.** A full backup requires separate explicit authorization.

## Preflight checks

1. Confirm `<backup-directory>` exists, is the intended target, and has sufficient free space. At audit time it existed, was empty, had inherited Modify ACL for Authenticated Users, and D: had about 284.9 GB free. No write probe was run.
2. Confirm the environment loader still resolves to Aiven `mysql-22f1fd88-srams.b.aivencloud.com:28296`, schema `srams_db`, expected user `avnadmin`. Compare only host/port/schema/user; never print DB URL or password.
3. Confirm CA file exists: `<EDI_1>\certificates\ca.pem`. The loader's TLS `DB_SSL_CA` was previously observed to point there.
4. Confirm local client: `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe` (observed version 8.0.46). Target server observed as MySQL 8.4.13.
5. Require a maintenance window or consistent snapshot expectation. All observed tables are InnoDB, so `--single-transaction` avoids table locks for consistent data reads; confirm no concurrent DDL during dump.

## Command to use only after backup approval

PowerShell command below uses `--password` without a value, which prompts interactively. Do not append a password, use `MYSQL_PWD`, or expose credentials in logs. `--result-file` writes the native dump bytes without PowerShell text redirection.

```powershell
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$backupFile = "<backup-directory>\srams_db_aiven_$stamp.sql"
if (Test-Path -LiteralPath $backupFile) { throw "Backup target already exists: $backupFile" }
if (-not (Test-Path -LiteralPath '<EDI_1>\certificates\ca.pem')) { throw 'Aiven CA certificate is missing.' }
& 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe' `
  --host=mysql-22f1fd88-srams.b.aivencloud.com --port=28296 --user=avnadmin --password `
  --ssl-mode=VERIFY_IDENTITY --ssl-ca='<EDI_1>\certificates\ca.pem' `
  --single-transaction --quick --routines --events --triggers --no-tablespaces `
  --set-gtid-purged=OFF --hex-blob --default-character-set=utf8mb4 `
  --result-file="$backupFile" srams_db
if ($LASTEXITCODE -ne 0) { throw "mysqldump failed with exit code $LASTEXITCODE" }
```

The command targets one database without `--databases`, so the SQL stream does not hardcode `USE srams_db`; this allows a later isolated restore test to direct the dump into a temporary schema. It does not create or alter the source database.

## Verify the backup artifact

After a successful, separately authorized dump:

```powershell
$item = Get-Item -LiteralPath $backupFile
if ($item.Length -le 0) { throw 'Backup file is empty.' }
Get-FileHash -LiteralPath $backupFile -Algorithm SHA256
```

Record exact file path, byte size, timestamp, SHA-256, client exit code, target identity and TLS mode in the deployment record. Do not treat a nonzero file/checksum alone as a restore test.

## Restore-test feasibility

`SHOW GRANTS` during the audit included `CREATE` and `DROP` privileges; the Aiven account appears capable of a temporary-schema restore, subject to Aiven quota/service policy. No temporary schema was created. Obtain approval that explicitly covers the temporary schema and its later removal. Use a unique isolated schema with the same `utf8mb4`/`utf8mb4_unicode_ci` defaults, restore the dump using the same TLS CA and an interactive/protected credential method, compare tables/columns/indexes/FKs and exact row counts against the source snapshot, then retain evidence before dropping the temporary schema. Stop if Aiven limits prevent isolation; do not overwrite or restore into `srams_db`.

At the audited snapshot the source had 30 tables, 363 columns, and no road rows; estimated dump and restore should be short, likely minutes. Duration has not been measured and should not be promised. The backup destination's write access is supported by ACL evidence but has not been verified by creating a file; verify before the dump and stop on access errors rather than choosing another destination.
