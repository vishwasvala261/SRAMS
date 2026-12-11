# Android Phase Handover — 2026-12-11

## Scope and status

This is a source-contract handover only; no Android implementation was started here. The project already contains a Kotlin shared GIS SDK and a citizen Android report activity. Prior handover evidence says the shared Kotlin SDK builds/tests, while the Android APK has not been built because Android SDK 35/`ANDROID_HOME` is unavailable. Recheck that environment before beginning the next phase.

## Verified backend contract from current source

### Citizen report submit

- `POST /api/v1/reports` (`gis_routes` blueprint; full route prefix `/api/v1`).
- No staff-auth decorator is present on this citizen endpoint; current Android client submits without an Authorization header. There is no citizen login/account-backed history in the inspected app; `ReportHistoryStore` is device-local. Confirm this public access model remains intended before production rollout.
- Request may be JSON without an image, or `multipart/form-data` with image part named `image`.
- Required numeric fields: `latitude`, `longitude` (WGS84 bounds).
- Optional: `location_accuracy_m` (finite, nonnegative), `camera_bearing_deg` (finite), `captured_at` (ISO timestamp), `issue_type`, `description` (server truncates to 2,000 characters). The current Android client submits coordinates, accuracy, location reading bearing, timestamp, issue type, description and JPEG bytes.
- Image limit: 10 MiB per citizen image (`max_image_upload_bytes`); general Flask request body cap is 32 MiB. Client-side SDK enforces the 10 MiB image cap.
- Success is HTTP 201 with `success` and `data`, including report/segment IDs, matching status/distance, duplicate group/reference IDs, privacy status and AI status/detections.
- Backend computes matching, duplicate grouping, privacy processing and YOLO inference. If privacy processing fails, AI is skipped. Citizen issue tags, model detections and verified municipal condition remain separate concepts.

### Report status/history

- `GET /api/v1/reports/{report_id}` returns matching/processing/privacy status, IDs, coordinates and AI detections. No staff-auth decorator was present on this route in source; report IDs are used by local device history. Avoid treating this as user-authenticated ownership.
- Existing Android SDK exposes `fetchCitizenReport(reportId)`; activity refreshes the latest ten local entries.
- `GET /api/v1/reports/{report_id}/preview` is built by the shared SDK as a URL for redacted preview access. Inspect/confirm deployment authorization and privacy behavior before adding broader UI use; the backend source says it serves only redacted, EXIF-stripped previews and never originals.

### Staff-only AI and engineer operations

- `POST /api/v1/ai/detect-damage`: staff principal required (administration or civil engineer), `multipart/form-data` image part `image`, 10 MiB image limit. Citizen submission already runs AI server-side, so the citizen app should not call this staff endpoint.
- Civil engineer login: `POST /api/engineers/login`, JSON `{ "identifier": "...", "password": "..." }`; successful response contains Bearer token, expiry and principal. Protected staff APIs accept `Authorization: Bearer <token>` (cookie session is also supported in relevant web flows). The current citizen app does not implement engineer login.
- Existing engineer inspection photo upload: `POST /api/engineer/inspections/{inspection_id}/photos`, multipart list field `photographs` (fallback `photos`), engineer auth required. Each photo is limited to 5 MiB; at most 20 photos per inspection. Allowed extensions are JPG/JPEG/PNG/WEBP and actual image bytes are verified.

## Current Android behavior/dependencies

- Citizen UI captures/selects photos, compresses the image to a longest dimension of 1920 pixels, gets GPS, submits through `SramsGisClient`, and stores a local history record.
- Current `captured_at` value is generated with `Instant.now()` when submission begins, not proven to be the shutter time. `camera_bearing_deg` is populated from the location reading's bearing; confirm whether this is true camera orientation before labeling it that way in UX or analytics.
- The SDK’s HTTP transport accepts a configurable API base URL and optional token provider. Gradle currently defaults the emulator URL to `http://10.0.2.2:5000`; production must use an HTTPS endpoint, and physical-device testing needs the correct reachable host.
- Android module targets SDK 35/minimum SDK 24, Java/Kotlin 17, MapLibre Android and Google Play Services Location. APK build is still blocked until Android SDK 35 is configured.
- Upload limits, backend reachability, TLS policy, user/report ownership, retention, consent, privacy failure UX, offline queueing/retry idempotency and production API host need explicit product/deployment confirmation.

## Not verified in this phase

No Android build, emulator/device run, upload against Aiven, authenticated engineer workflow, browser GIS validation, live API mutation, or schema compatibility test was performed. Database deployment remains blocked on CA trust-chain validation.
