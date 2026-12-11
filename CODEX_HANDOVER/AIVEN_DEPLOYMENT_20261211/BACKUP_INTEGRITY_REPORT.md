# Backup Integrity Report — 2026-12-11

## Verified facts

- Artifact: `<backup-directory>\srams_db_aiven_verified_20261211_080903.sql`
- Exists and is non-empty: **119,246 bytes**.
- SHA-256: `35790DFF92EBEC809074C8C5F57E71CCB20384C2D8756B06C156393B10569F5E` — matches the supplied recorded hash exactly.
- The dump has plausible `CREATE TABLE` and `INSERT` content, a final `UNLOCK TABLES`, session-setting restore statements, and `-- Dump completed on 2026-12-11 8:11:13` at EOF. It is not visibly truncated by these checks.
- The preceding reported `mysqldump` exit code was 0.
- Invalid earlier artifact `<backup-directory>\srams_db_aiven_20261211_065618.sql` remains a separate 0-byte file; it was not used, removed or overwritten.

## Status boundary

- Backup gate: **PASS** for proceeding to connection/preflight attempts.
- Restoreability: **not verified**. No isolated restore environment was used and production Aiven was not a restore target.
- SQL payload rows and operational values were not displayed.
- This verification read only local backup metadata/content markers; it did not connect to Aiven.
