# SRAMS GitHub Security Audit

**Audit date:** 2026-12-11  
**Scope:** Release copy prepared in the separate SRAMS_GITHUB_RELEASE directory.

## Sensitive material

- Targeted scan of release text/config files found no credential assignments, embedded connection URLs with passwords, private-key headers, or machine-specific workspace paths.
- No real .env, CA certificate, private key, database dump, or backup is included. The environment files are templates with REPLACE_WITH_... placeholders.
- Model weights and the showcase image are excluded because redistribution rights were not established. No dummy model is included; AI damage inference is disabled by default until an operator supplies an authorized model.
- node_modules, dist, build outputs, local storage, caches, and runtime artifacts are excluded from Git.
- No Aiven or local database connection, migration, import, or backfill was run during release preparation.

## Runtime safety defaults

- SRAMS_AUTO_SCHEMA_BOOTSTRAP=0 and DB_MIGRATION_ENABLED=false in both environment templates.
- The Windows start and verification scripts force bootstrap off and migrations disabled for their optional read-only connectivity probe.
- The templates do not contain local MySQL credentials or a local MySQL fallback.
- MySQL configuration requires an explicit readable CA and enables certificate and hostname verification.

## Licensing and provenance

- No project-level LICENSE was added; the owner did not authorize selecting one. Publication therefore does not grant a project-wide reuse license.
- THIRD_PARTY_NOTICES.md records the identified OpenStreetMap, government data, Pune boundary, Gradle, and model/software provenance. Unclear model assets were excluded.
- The project owner should resolve the project license and any remaining third-party data terms before inviting reuse or redistribution.

## Decision

The release passed the targeted secret-file/content checks described above. This is not a guarantee of absence of every possible secret; the repository was also checked for sensitive filenames and the excluded local credential sources were not copied. Existing main remains unchanged; only the separately requested new-main branch is published.
