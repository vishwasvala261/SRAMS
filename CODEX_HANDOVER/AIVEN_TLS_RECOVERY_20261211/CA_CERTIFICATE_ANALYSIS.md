# CA Certificate Analysis — 2026-12-11

## Verified facts

- Configured certificate: `<EDI_1>\certificates\ca.pem`; it exists, is 1,541 bytes, and contains one PEM certificate.
- File SHA-256: `A00B38B4DAF79ADA9D2C7AB5D9D86D285A78DDA722F3BD70504229AFBA281C78`.
- X.509 subject and issuer are the same Aiven project CA (`CN=ce60e799-94b1-4886-b47f-7aaed5405051 Project CA`); it is self-issued and valid from 2026-12-09 17:36:55 UTC through 2036-12-06 17:36:55 UTC.
- Certificate DER SHA-256 fingerprint: `AF55377120EFAA8EDC952526D16A183EB44FDA46C55AD30C4641AC672AC86414`.
- `provider-ca.pem` exists and is byte-for-byte identical to the configured certificate. No distinct current Aiven CA bundle was found in the searched Downloads/certificates/project directories. The other `.pem` found was a vendored general-purpose `certifi` bundle, not an Aiven CA candidate.
- Using explicit PyMySQL `ssl_ca`, `ssl_verify_cert=True`, and `ssl_verify_identity=True` succeeded against the expected Aiven hostname. This proves the configured CA currently validates that endpoint’s certificate and hostname.

## Diagnosis of the earlier reported error

The earlier diagnostic call combined a PyMySQL `ssl` dictionary (`{"ca": path}`) with top-level `ssl_verify_cert` and `ssl_verify_identity` flags. PyMySQL’s constructor rebuilds/replaces that dictionary when those top-level flags are present, but the call did not also pass `ssl_ca`; the CA path was therefore dropped. The resulting self-signed-chain error was caused by the diagnostic argument combination, not evidence that the CA file was stale. The corrected direct-argument call passed the CA and strict verification together.

No CA file was overwritten, no new CA was downloaded, and `.env` was not changed.
