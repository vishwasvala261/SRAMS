# Aiven Connection Verification — 2026-12-11

## Result: PASS with certificate and hostname verification

Using the application configuration after the TLS correction, the connection matched the expected host `mysql-22f1fd88-srams.b.aivencloud.com`, port `28296`, database `srams_db`, and user `avnadmin`. No credential or connection string was printed.

Verified over the authenticated connection:

- `DATABASE()` = `srams_db`.
- Server version = `8.4.13`.
- Authenticated user matches `avnadmin`.
- TLS cipher status is nonempty.
- PyMySQL certificate verification and hostname identity verification are both explicitly enabled.

The pre-correction failed attempts were read-only connection attempts and executed no SQL. The current successful probe used only `SELECT DATABASE(), VERSION(), CURRENT_USER()` and `SHOW STATUS LIKE 'Ssl_cipher'`.

No local MySQL fallback occurred. No schema bootstrap, DDL or DML ran.
