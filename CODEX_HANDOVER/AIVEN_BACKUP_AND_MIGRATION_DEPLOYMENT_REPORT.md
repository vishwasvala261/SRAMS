# Aiven Backup and Migration Deployment Report

Date: 2026-12-11 (Asia/Kolkata)

## Execution status

**Stopped at Phase B: backup authentication.** The attached prompt authorizes the backup and migrations 014–017 subject to its safety gates. The user reported that the manual backup-directory write probe succeeded. Fresh local preflight checks passed and the reviewed `mysqldump` command was launched with `--password`, `--ssl-mode=VERIFY_IDENTITY`, and the configured CA. The prompt could not be accessed by the user; the connection attempt ended with MySQL error 1045 (`using password: NO`). No password was provided or exposed. The dump left a zero-byte file, preserved below. Because the backup gate failed, no live schema inspection or DDL was started.

## Completed evidence

- Latest full backend regression: **190 passed, 0 failed, 0 skipped**, exit code 0, using the configured Python environment and D: test temp path (see `FINAL_REGRESSION_AND_AIVEN_BACKUP_REPORT.md`). Not rerun in this continuation.
- Fresh configuration comparison matched host `mysql-22f1fd88-srams.b.aivencloud.com`, port `28296`, schema `srams_db`, and user `avnadmin`; values were checked in memory without printing secrets.
- Configured CA path matched `<EDI_1>\certificates\ca.pem`; the certificate file exists.
- Dump client exists at `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe`, version 8.0.46. Local help confirmed all required options.
- `<backup-directory>` exists. D: had 281,340,891,136 bytes free at the fresh check. The user reports successful manual write-probe verification.
- Fresh timestamped target was absent before execution: `<backup-directory>\srams_db_aiven_20261211_065618.sql`.

## Backup artifact

The backup attempt did **not** succeed. The following empty output was preserved and not overwritten or deleted:

- Path: `<backup-directory>\srams_db_aiven_20261211_065618.sql`
- Size: `0` bytes
- Last write time reported by PowerShell: `2026-12-11 06:56:33`
- SHA-256: `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` (hash of an empty file; not evidence of a valid backup)
- Client result: exit code `2`; MySQL error `1045`, access denied for `avnadmin` from the client address, `using password: NO`.

Do not use this file as a backup and do not retry to this path. Any later attempt must use a new, collision-checked timestamped filename and a secure interactive prompt that the operator can actually access. TLS identity verification was requested by the client, but no authenticated backup completed.

## Database deployment status

- Fresh live schema preflight: **NOT RUN**.
- Duplicate FK inspection/repair: **NOT RUN**.
- Migrations 014, corrected 015, 016, and 017: **NOT RUN**.
- Corridor backfill, OSM import, restore test, and application startup/integration: **NOT RUN**.
- DDL/DML or production schema/data changes: **none**.
- Credentials exposed: **no**.

## Required next step

Provide an accessible secure way to satisfy the interactive `mysqldump` password prompt without placing a password in chat or a command-line argument. Then repeat the endpoint, disk-space, directory, and timestamp-collision checks; create a new dump; and verify successful exit, nonzero size, and SHA-256. Only after that backup gate passes may a fresh read-only Aiven schema preflight begin. Follow the original stop conditions for all later steps. No migration status should be inferred from prior audits.

**Last successful stage:** Fresh local configuration, CA, dump-client/options, disk, destination existence, and output-name preflight. **Current gate:** Accessible secure interactive authentication and successful backup. **Production state:** No schema/data modifications; live schema was not inspected in this continuation.
