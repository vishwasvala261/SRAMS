# Blockers and Remaining Work — 2026-12-11

## Current decision: NO-GO for migrations

1. **TLS validation blocker:** DNS and PowerShell TCP port checks succeed, but PyMySQL with certificate and hostname verification enabled fails with `CERTIFICATE_VERIFY_FAILED: self-signed certificate in certificate chain`. Authentication and SQL have not been reached.
2. **Current CA pairing unknown:** configured CA file is present and has fingerprint recorded in `AIVEN_CONNECTION_VERIFICATION.md`; it has not been confirmed against the current project CA in the Aiven Console.
3. **Runtime TLS configuration gap:** `build_database_connect_args()` supplies the CA but does not explicitly request PyMySQL certificate and hostname verification. This must be corrected and tested before app traffic is pointed at Aiven; no source change was made during this phase.
4. **Restore check pending:** existing dump integrity passed; isolated restore was not performed.
5. **Live schema remains unknown:** no schema/catalog queries were made.
6. **FK, collation and migrations 014–017 remain unverified and unapplied.**
7. **No Aiven application compatibility test occurred.**

## Safe resume order

1. Obtain the current project CA bundle from the intended Aiven service in the Aiven Console; verify the file/fingerprint and update the configured CA through the normal secure process. Preserve the old CA.
2. Update the runtime connection configuration to require CA and hostname verification; verify that behavior against Aiven using the current CA before application traffic.
3. Retry connection using TLS identity verification only. Confirm the exact schema, server version, authenticated user and active cipher without logging credentials.
4. Perform read-only schema/FK/collation/orphan preflight.
5. For any proposed destructive FK repair, provide evidence and exact SQL for separate approval before execution.
6. Apply and verify 014, corrected 015, 016 and 017 one at a time only when each precondition is exact. Stop on partial/conflicting state.
7. Perform safe backend compatibility checks and complete the Android handover already captured in `ANDROID_PHASE_HANDOVER.md`.

No database setting was weakened to make the connection succeed.
