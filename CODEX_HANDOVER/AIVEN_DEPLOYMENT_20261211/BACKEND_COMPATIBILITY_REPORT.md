# Backend Compatibility — 2026-12-11

## Aiven integration: NOT VERIFIED

No application startup or API request used Aiven in this phase. Strict TLS verification failed before SQL, so runtime ORM compatibility with the live schema cannot be assessed. Do not claim Aiven integration passed.

Source review found the standard `build_database_connect_args()` supplies `DB_SSL_CA` as a CA path but does not explicitly set PyMySQL certificate/hostname verification flags. This phase did not edit source. Before production use, make the runtime TLS policy explicit and test it against the current Aiven CA; do not start the app on an unverified connection.

Prior evidence, not rerun here: the SQLite-backed full backend suite passed after the OSM changes (205 tests collected; exit 0); this does not verify Aiven schema compatibility. No production data-mutating test ran.

After schema deployment, run safe read-only compatibility checks and selected non-mutating GETs with the app explicitly pointed at Aiven and bootstrap disabled. Do not run report/inspection POSTs, registration, maintenance updates, cleanup tests, `create_all()`, or mutating CLI commands against production. Report SQLite/mock evidence separately from Aiven evidence.
