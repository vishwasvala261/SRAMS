# Aiven Connection Verification — 2026-12-11

## Result: BLOCKED at strict TLS certificate validation

### Verified facts

- Sanitized runtime configuration matched the intended endpoint identity: host `mysql-22f1fd88-srams.b.aivencloud.com`, port `28296`, schema `srams_db`, user `avnadmin`.
- Configured CA path matched `<EDI_1>\certificates\ca.pem`; the file exists (1,541 bytes; SHA-256 `A00B38B4DAF79ADA9D2C7AB5D9D86D285A78DDA722F3BD70504229AFBA281C78`).
- DNS resolved and PowerShell TCP check to port 28296 succeeded.
- PyMySQL connection attempts explicitly enabled `ssl_verify_cert=True` and `ssl_verify_identity=True` with the configured CA. Both failed before MySQL authentication/query with error 2003; sanitized driver detail was `[SSL: CERTIFICATE_VERIFY_FAILED] ... self-signed certificate in certificate chain`.
- Source inspection also found `build_database_connect_args()` currently passes the CA path but does not explicitly pass PyMySQL's `ssl_verify_cert` or `ssl_verify_identity` flags. No app was started. Do not infer strict identity verification for the standard runtime from the CA path alone.
- Authentication user, `DATABASE()`, server version, and TLS cipher therefore remain **unverified**.

### Inference, not established root cause

The TLS trust chain presented by the endpoint does not validate against the configured CA file in this Python client. A stale/wrong project CA (including CA rotation), an incorrect service/CA pairing, or an unexpected chain are possibilities. The current cause is not distinguished because the certificate was not accepted and the Aiven Console’s current CA bundle was not independently checked.

Aiven documents that MySQL `VERIFY_CA`/`VERIFY_IDENTITY` requires the project CA and that a CA rotation can make clients fail until they update to the current bundle: [Aiven TLS certificate guidance](https://aiven.io/docs/platform/concepts/tls-ssl-certificates). Do not turn off identity validation.

## Required next step

Download the current project CA bundle from the intended Aiven service’s Connection information in the Aiven Console. Compare its fingerprint and use the approved CA path/configuration, preserving the old file until the new file is independently verified. Then retry a sanitized, TLS identity-verified connection. No SQL query was run in this phase.

No local MySQL fallback, environment edit, credential output, schema bootstrap, migration or database write occurred.
