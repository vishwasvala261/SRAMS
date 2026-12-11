# SRAMS Citizen Android API Integration Guide

This is the primary handoff document for integrating the **SRAMS Citizen Android application** with the existing **SRAMS Flask backend** and **Aiven MySQL (`srams_db`)** database.

---

## 1. Architecture Overview

- **Backend:** Python Flask REST API (`backend/run.py` -> `backend/app/__init__.py`)
- **Database:** Aiven MySQL (`srams_db`) accessed **exclusively by the Flask backend** via SQLAlchemy.
  - Citizen tables (`backend/migrations/018_citizen_database_module.sql`): `citizens`, `citizen_sessions`, `citizen_reports`, `citizen_report_attachments`, `citizen_report_status_history`, `citizen_report_comments`, `citizen_notifications`, `ai_detection_results`, `image_privacy_records`.
  - **Never** connect Android directly to MySQL or ship MySQL credentials / `ca.pem` in the APK.
- **GIS & Road Matching:** Reuses `road_corridors`, `road_segments`, `match_report_to_segment` (35 m threshold), `detect_duplicate_report`, `process_image_privacy`, and `detect_road_damage`.
- **File Storage:** Uploaded complaint photos are stored on disk under `backend/storage/inspections_citizen/<citizen_id>/<report_id>/`; MySQL stores relative paths and metadata only.

---

## 2. Backend Startup & Environment Configuration

See [CITIZEN_BACKEND_SETUP.md](CITIZEN_BACKEND_SETUP.md) for the full `.env` reference.

Quick start from repository root (`D:\SRAMS-checkpoint`):
1. Copy `.env.example` to `.env` and fill in Aiven MySQL credentials (`DB_HOST`, `DB_PORT`, `DB_NAME=srams_db`, `DB_USER`, `DB_PASSWORD`, `DB_SSL_CA=ca.pem`) and `SECRET_KEY`.
2. For Android emulator or physical device testing on LAN, set:
   - `FLASK_HOST=0.0.0.0`
   - `FLASK_PORT=5000`
   - `SESSION_COOKIE_SECURE=false`
3. Start the server:
   ```powershell
   python backend/run.py
   ```
4. Verify health: `GET http://127.0.0.1:5000/api/locations/health` -> `{"status":"ok"}`.

> **Note on `VITE_MAPTILER_API_KEY`:** Used only by the React web frontend for MapTiler tiles. The Android app does **not** need this key for Citizen APIs.

---

## 3. Android Base URL & Network Configuration

Keep `BASE_URL` configurable (e.g., via `BuildConfig` / `local.properties`), never hardcoded:

| Environment | Base URL | Notes |
| --- | --- | --- |
| **Android Emulator** | `http://10.0.2.2:5000/` | Routes to host PC `127.0.0.1:5000` |
| **Physical Device (LAN)** | `http://<PC_LAN_IP>:5000/` | Requires `FLASK_HOST=0.0.0.0`, Windows Firewall TCP `5000` allowed, same Wi-Fi |
| **Production** | `https://<your-domain>/` | HTTPS required; backend must set `FLASK_ENV=production` & `SESSION_COOKIE_SECURE=true` |

---

## 4. Authentication, Cookies & CSRF (OkHttp)

The Citizen Backend uses **server-side sessions (`citizen_sessions`) backed by an `HttpOnly` Flask session cookie** + **`X-CSRF-Token`** on state-changing requests. It does **not** use Bearer tokens for citizens.

Citizen sessions are stored under key `csid` inside the Flask cookie (`srams_admin_session`), completely isolated from Admin (`sid`) and Engineer (`esid`) sessions.

### How Android (OkHttp / Retrofit) Must Handle Auth & CSRF
1. **Use a persistent `CookieJar` in `OkHttpClient`** so `srams_admin_session` is saved on `/register` and `/login` and sent automatically on all subsequent requests (including `GET` image attachment requests).
2. **Capture `csrf_token`** from the JSON response body of:
   - `POST /api/citizen/auth/register`
   - `POST /api/citizen/auth/login`
   - `GET /api/citizen/auth/me`
3. **Attach `X-CSRF-Token: <csrf_token>`** via an OkHttp `Interceptor` on every `POST`, `PUT`, `PATCH`, and `DELETE` request (including `POST /api/citizen/auth/logout`).
4. **Do not send a fake `Origin` header** from native Android requests (the backend validates `Origin` only when present, to protect browsers).

---

## 5. Verified Citizen Endpoints

### 5.1 Register Citizen
- **Method & Path:** `POST /api/citizen/auth/register`
- **Auth / CSRF:** Public / No CSRF required
- **Content-Type:** `application/json`
- **Required fields:** `full_name` (2–120 chars), `email` (valid email, max 254), `mobile_number` (7–20 chars matching `[0-9+\-\s()]{7,20}`), `password` (8–128 chars)
- **Optional fields:** None
- **Example Request:**
  ```json
  {
    "full_name": "Asha Patil",
    "email": "asha@example.com",
    "mobile_number": "+91 9876543210",
    "password": "SecretPass123!"
  }
  ```
- **Success (`201 Created`):** Sets `srams_admin_session` cookie.
  ```json
  {
    "success": true,
    "authenticated": true,
    "message": "Citizen account registered successfully.",
    "csrf_token": "<64-char-hex>",
    "session": { "expires_at": "2026-12-11T22:30:00+00:00" },
    "citizen": {
      "citizen_id": "CIT-1A2B3C4D5E6F",
      "full_name": "Asha Patil",
      "email": "asha@example.com",
      "mobile_number": "+91 9876543210",
      "account_status": "ACTIVE",
      "created_at": "2026-12-11T14:30:00+00:00",
      "updated_at": "2026-12-11T14:30:00+00:00"
    }
  }
  ```
- **Errors:** `400` (`INVALID_REQUEST`, `VALIDATION_ERROR`), `403` (`FORBIDDEN_ORIGIN`), `409` (`EMAIL_ALREADY_REGISTERED`), `429` (`RATE_LIMIT_EXCEEDED`), `500` (`REGISTRATION_FAILED`), `503` (`SERVICE_UNAVAILABLE`).

### 5.2 Login
- **Method & Path:** `POST /api/citizen/auth/login`
- **Auth / CSRF:** Public / No CSRF required
- **Content-Type:** `application/json`
- **Required fields:** `email`, `password` (1–128 chars)
- **Optional fields:** None
- **Example Request:**
  ```json
  { "email": "asha@example.com", "password": "SecretPass123!" }
  ```
- **Success (`200 OK`):** Sets `srams_admin_session` cookie, revokes any prior citizen session cookie.
  ```json
  {
    "success": true,
    "authenticated": true,
    "message": "Signed in successfully.",
    "csrf_token": "<64-char-hex>",
    "session": { "expires_at": "2026-12-11T22:30:00+00:00" },
    "citizen": {
      "citizen_id": "CIT-1A2B3C4D5E6F",
      "full_name": "Asha Patil",
      "email": "asha@example.com",
      "mobile_number": "+91 9876543210",
      "account_status": "ACTIVE",
      "created_at": "2026-12-11T14:30:00+00:00",
      "updated_at": "2026-12-11T14:30:00+00:00"
    }
  }
  ```
- **Errors:** `400` (`INVALID_REQUEST`, `VALIDATION_ERROR`), `401` (`INVALID_CREDENTIALS`), `403` (`ACCOUNT_DISABLED`, `FORBIDDEN_ORIGIN`), `429` (`RATE_LIMIT_EXCEEDED`), `500` (`AUTHENTICATION_FAILED`), `503` (`SERVICE_UNAVAILABLE`).

### 5.3 Verify Current Session
- **Method & Path:** `GET /api/citizen/auth/me`
- **Auth / CSRF:** Cookie required / No CSRF
- **Content-Type:** None
- **Required / Optional fields:** None
- **Success (`200 OK`):**
  ```json
  {
    "success": true,
    "authenticated": true,
    "csrf_token": "<64-char-hex>",
    "session": { "expires_at": "2026-12-11T22:30:00+00:00" },
    "citizen": { "citizen_id": "CIT-1A2B3C4D5E6F", "full_name": "Asha Patil", "email": "asha@example.com", "mobile_number": "+91 9876543210", "account_status": "ACTIVE", "created_at": "...", "updated_at": "..." }
  }
  ```
- **Errors:** `401` (`UNAUTHORIZED` — missing/expired/revoked), `403` (`ACCOUNT_DISABLED`), `500` (`SESSION_CHECK_FAILED`), `503` (`SERVICE_UNAVAILABLE`).

### 5.4 Logout
- **Method & Path:** `POST /api/citizen/auth/logout`
- **Auth / CSRF:** Cookie optional / `X-CSRF-Token` required if an active valid session cookie is present
- **Content-Type:** None (empty body)
- **Success (`200 OK`):** Revokes server-side session and clears `csid`.
  ```json
  { "success": true, "authenticated": false, "message": "Signed out." }
  ```
- **Errors:** `403` (`CSRF_INVALID`).

---

### 5.5 Get Profile
- **Method & Path:** `GET /api/citizen/profile`
- **Auth / CSRF:** Cookie required / No CSRF
- **Success (`200 OK`):**
  ```json
  {
    "success": true,
    "citizen": {
      "citizen_id": "CIT-1A2B3C4D5E6F",
      "full_name": "Asha Patil",
      "email": "asha@example.com",
      "mobile_number": "+91 9876543210",
      "account_status": "ACTIVE",
      "created_at": "...",
      "updated_at": "..."
    }
  }
  ```
- **Errors:** `401` (`UNAUTHORIZED`), `403` (`ACCOUNT_DISABLED`), `503` (`SERVICE_UNAVAILABLE`).

### 5.6 Update Profile
- **Method & Path:** `PUT /api/citizen/profile`
- **Auth / CSRF:** Cookie required / `X-CSRF-Token` required
- **Content-Type:** `application/json`
- **Required fields:** `full_name` (2–120 chars), `mobile_number` (7–20 chars)
- **Example Request:**
  ```json
  { "full_name": "Asha R. Patil", "mobile_number": "9876500000" }
  ```
- **Success (`200 OK`):**
  ```json
  { "success": true, "message": "Profile updated.", "citizen": { "...": "..." } }
  ```
- **Errors:** `400` (`VALIDATION_ERROR`), `401` (`UNAUTHORIZED`), `403` (`CSRF_INVALID`), `503` (`SERVICE_UNAVAILABLE`).

### 5.7 Change Password
- **Method & Path:** `PUT /api/citizen/profile/password`
- **Auth / CSRF:** Cookie required / `X-CSRF-Token` required
- **Content-Type:** `application/json`
- **Required fields:** `current_password`, `new_password` (8–128 chars)
- **Example Request:**
  ```json
  { "current_password": "SecretPass123!", "new_password": "NewSecretPass123!" }
  ```
- **Success (`200 OK`):**
  ```json
  { "success": true, "message": "Password updated successfully." }
  ```
- **Errors:** `400` (`VALIDATION_ERROR`), `401` (`UNAUTHORIZED`), `403` (`CSRF_INVALID`), `503` (`SERVICE_UNAVAILABLE`).

### 5.8 Update Account Status (Disable/Activate)
- **Method & Path:** `PATCH /api/citizen/profile/status`
- **Auth / CSRF:** Cookie required / `X-CSRF-Token` required
- **Content-Type:** `application/json`
- **Required fields:** `account_status` (`"ACTIVE"` or `"DISABLED"`)
- **Example Request:**
  ```json
  { "account_status": "DISABLED" }
  ```
- **Success (`200 OK`):** When set to `DISABLED`, all active sessions are revoked and `csid` is cleared.
  ```json
  { "success": true, "message": "Account status updated.", "citizen": { "account_status": "DISABLED", "...": "..." } }
  ```
- **Errors:** `400` (`VALIDATION_ERROR`), `401` (`UNAUTHORIZED`), `403` (`CSRF_INVALID`), `503` (`SERVICE_UNAVAILABLE`).

---

### 5.9 Submit Complaint (with Multiple Photographs & GPS)
- **Method & Path:** `POST /api/citizen/complaints`
- **Auth / CSRF:** Cookie required / `X-CSRF-Token` required
- **Content-Type:** `multipart/form-data` (recommended for photos) or `application/json` (without photos)
- **Required fields:**
  - `title` (4–200 chars)
  - `description` (10–2000 chars)
  - `latitude` (float, `-90.0` to `90.0`)
  - `longitude` (float, `-180.0` to `180.0`)
- **Optional fields:**
  - `category`: `pothole` (default), `crack`, `waterlogging`, `surface_damage`, `shoulder_erosion`, `drainage_blockage`, `signage_hazard`, `other`
  - `location_accuracy_m`: non-negative float (metres)
  - `photographs` (multi-part files; also accepts `attachments` or single `image`): `.jpg`, `.jpeg`, `.png`, `.webp`, max **5 MB** per file, max **10** files per complaint, max **32 MB** total request.
- **Example Multipart Request:**
  - Part `title`: `"Deep pothole on FC Road"`
  - Part `category`: `"pothole"`
  - Part `description`: `"Large pothole near bus stop causing traffic slowdown."`
  - Part `latitude`: `"18.5200"`
  - Part `longitude`: `"73.8500"`
  - Part `location_accuracy_m`: `"8.5"`
  - Part `photographs`: `photo1.jpg` (`image/jpeg`)
  - Part `photographs`: `photo2.png` (`image/png`)
- **Success (`201 Created`):**
  ```json
  {
    "success": true,
    "complaint": {
      "report_id": "a91b2c3d-...",
      "citizen_id": "CIT-1A2B3C4D5E6F",
      "title": "Deep pothole on FC Road",
      "category": "pothole",
      "description": "Large pothole near bus stop causing traffic slowdown.",
      "latitude": 18.52,
      "longitude": 73.85,
      "location_accuracy_m": 8.5,
      "road_id": "COR-CIT-1",
      "segment_id": "SEG-CIT-1",
      "road_name": "FC Road",
      "matching_status": "matched",
      "match_distance_m": 0.0,
      "processing_status": "received",
      "complaint_status": "SUBMITTED",
      "privacy_status": "pending_manual_review",
      "attachment_count": 2,
      "submitted_at": "2026-12-11T20:00:00+05:30",
      "updated_at": "2026-12-11T20:00:00+05:30",
      "attachments": [
        {
          "attachment_id": "att-uuid-1",
          "original_filename": "photo1.jpg",
          "mime_type": "image/jpeg",
          "file_size_bytes": 124500,
          "uploaded_at": "2026-12-11T20:00:00+05:30",
          "url": "/api/citizen/complaints/a91b2c3d-.../attachments/att-uuid-1"
        }
      ],
      "status_history": [
        {
          "history_id": "hist-uuid-1",
          "previous_status": null,
          "new_status": "SUBMITTED",
          "changed_by_type": "CITIZEN",
          "changed_by_id": "CIT-1A2B3C4D5E6F",
          "changed_at": "2026-12-11T20:00:00+05:30",
          "remarks": "Complaint submitted by citizen."
        }
      ],
      "comments": [],
      "ai_detections": []
    }
  }
  ```
- **GIS Matching Behavior:** Uses the existing 35 m threshold (`GIS_GPS_MATCH_MAX_DISTANCE_M`). If no road segment matches or GPS accuracy exceeds `50 m`, the complaint is still saved with `road_id: null`, `segment_id: null`, and `matching_status` set to `"unmatched_no_road"` or `"unmatched_low_accuracy"`.
- **Errors:** `400` (`VALIDATION_ERROR`), `401` (`UNAUTHORIZED`), `403` (`CSRF_INVALID`, `FORBIDDEN`), `413` (`INVALID_REQUEST`), `500` (`COMPLAINT_SUBMIT_FAILED`), `503` (`SERVICE_UNAVAILABLE`).

### 5.10 List Citizen Complaints
- **Method & Path:** `GET /api/citizen/complaints`
- **Auth / CSRF:** Cookie required / No CSRF
- **Optional Query Params:** `status` (`SUBMITTED`, `UNDER_REVIEW`, `ASSIGNED`, `IN_PROGRESS`, `RESOLVED`, `REJECTED`)
- **Success (`200 OK`):** Returns summary objects (without nested `attachments`/`status_history`/`comments`/`ai_detections`).
  ```json
  { "success": true, "complaints": [ { "report_id": "...", "title": "...", "complaint_status": "SUBMITTED", "attachment_count": 2, "...": "..." } ] }
  ```
- **Errors:** `401` (`UNAUTHORIZED`), `503` (`SERVICE_UNAVAILABLE`).

### 5.11 Get Complaint Details
- **Method & Path:** `GET /api/citizen/complaints/{report_id}`
- **Auth / CSRF:** Cookie required / No CSRF
- **Success (`200 OK`):** `{"success": true, "complaint": { ...full detail object... }}`
- **Errors:** `401` (`UNAUTHORIZED`), `403` (`FORBIDDEN` if owned by another citizen), `404` (`NOT_FOUND`), `503` (`SERVICE_UNAVAILABLE`).

### 5.12 Upload Additional Attachments
- **Method & Path:** `POST /api/citizen/complaints/{report_id}/attachments`
- **Auth / CSRF:** Cookie required / `X-CSRF-Token` required
- **Content-Type:** `multipart/form-data`
- **Required fields:** `attachments` or `photographs` (1 or more image files; total per complaint <= 10, <= 5 MB each)
- **Success (`200 OK`):** `{"success": true, "complaint": { ...updated full complaint... }}`
- **Errors:** `400` (`VALIDATION_ERROR`), `401` (`UNAUTHORIZED`), `403` (`CSRF_INVALID`, `FORBIDDEN`), `404` (`NOT_FOUND`), `413` (`INVALID_REQUEST`), `503` (`SERVICE_UNAVAILABLE`).

### 5.13 Retrieve Protected Attachment
- **Method & Path:** `GET /api/citizen/complaints/{report_id}/attachments/{attachment_id}`
- **Auth / CSRF:** Cookie required (owner only) / No CSRF
- **Success (`200 OK`):** Binary image stream (`image/jpeg`, `image/png`, or `image/webp`) with `Cache-Control: private, no-store` and `X-Content-Type-Options: nosniff`.
- **Errors:** `401` (`UNAUTHORIZED`), `403` (`FORBIDDEN`), `404` (`NOT_FOUND`), `503` (`SERVICE_UNAVAILABLE`).

### 5.14 Get Complaint Status History
- **Method & Path:** `GET /api/citizen/complaints/{report_id}/history`
- **Auth / CSRF:** Cookie required / No CSRF
- **Success (`200 OK`):** `{"success": true, "history": [ ... ]}`
- **Errors:** `401` (`UNAUTHORIZED`), `403` (`FORBIDDEN`), `404` (`NOT_FOUND`), `503` (`SERVICE_UNAVAILABLE`).

### 5.15 List Complaint Comments
- **Method & Path:** `GET /api/citizen/complaints/{report_id}/comments`
- **Auth / CSRF:** Cookie required / No CSRF
- **Success (`200 OK`):** `{"success": true, "comments": [ ... ]}`
- **Errors:** `401` (`UNAUTHORIZED`), `403` (`FORBIDDEN`), `404` (`NOT_FOUND`), `503` (`SERVICE_UNAVAILABLE`).

### 5.16 Post Complaint Comment
- **Method & Path:** `POST /api/citizen/complaints/{report_id}/comments`
- **Auth / CSRF:** Cookie required / `X-CSRF-Token` required
- **Content-Type:** `application/json`
- **Required fields:** `message` (2–2000 chars)
- **Example Request:**
  ```json
  { "message": "Please inspect before evening peak hours." }
  ```
- **Success (`201 Created`):**
  ```json
  {
    "success": true,
    "comment": {
      "comment_id": "cmt-uuid-1",
      "author_type": "CITIZEN",
      "author_id": "CIT-1A2B3C4D5E6F",
      "author_name": "Asha Patil",
      "message": "Please inspect before evening peak hours.",
      "created_at": "2026-12-11T20:05:00+05:30"
    }
  }
  ```
- **Errors:** `400` (`VALIDATION_ERROR`), `401` (`UNAUTHORIZED`), `403` (`CSRF_INVALID`, `FORBIDDEN`), `404` (`NOT_FOUND`), `503` (`SERVICE_UNAVAILABLE`).

### 5.17 List Notifications
- **Method & Path:** `GET /api/citizen/notifications`
- **Auth / CSRF:** Cookie required / No CSRF
- **Success (`200 OK`):**
  ```json
  {
    "success": true,
    "unread_count": 1,
    "notifications": [
      {
        "notification_id": "note-uuid-1",
        "report_id": "a91b2c3d-...",
        "notification_type": "COMPLAINT_SUBMITTED",
        "title": "Complaint submitted successfully",
        "message": "Your road complaint 'Deep pothole on FC Road' has been registered and queued for review.",
        "action_url": "/citizen/complaints/a91b2c3d-...",
        "is_read": false,
        "created_at": "2026-12-11T20:00:00+05:30",
        "read_at": null
      }
    ]
  }
  ```
- **Errors:** `401` (`UNAUTHORIZED`), `503` (`SERVICE_UNAVAILABLE`).

### 5.18 Mark Notification Read
- **Method & Path:** `POST /api/citizen/notifications/{notification_id}/read`
- **Auth / CSRF:** Cookie required / `X-CSRF-Token` required
- **Success (`200 OK`):**
  ```json
  { "success": true, "notification": { "notification_id": "note-uuid-1", "is_read": true, "read_at": "2026-12-11T20:10:00+05:30" } }
  ```
- **Errors:** `401` (`UNAUTHORIZED`), `403` (`CSRF_INVALID`, `FORBIDDEN`), `404` (`NOT_FOUND`), `503` (`SERVICE_UNAVAILABLE`).

### 5.19 Mark All Notifications Read
- **Method & Path:** `POST /api/citizen/notifications/read-all`
- **Auth / CSRF:** Cookie required / `X-CSRF-Token` required
- **Success (`200 OK`):**
  ```json
  { "success": true, "updated_count": 2 }
  ```
- **Errors:** `401` (`UNAUTHORIZED`), `403` (`CSRF_INVALID`), `503` (`SERVICE_UNAVAILABLE`).

---

## 6. Department & Location Directory Endpoints (Read-Only)

All endpoints below are public `GET` endpoints (no auth or CSRF required):

1. `GET /api/locations/health` -> `200`: `{"status": "ok"}`
2. `GET /api/locations/states` -> `200`: JSON list of states (`state_id`, `state_name`, etc.)
3. `GET /api/locations/districts?state_id=<state_id>` -> `200`: JSON list of districts (`400` if `state_id` missing)
4. `GET /api/locations/body-types` -> `200`: JSON list of municipal body types
5. `GET /api/locations/bodies?district_id=<district_id>&type=<body_type>` (optional `&state_id=`) -> `200`: JSON list of governing bodies (`400` if missing/invalid)
6. `GET /api/departments?governing_body_id=<governing_body_id>` -> `200`:
   ```json
   {
     "items": [
       {
         "department_id": "DEPT-...",
         "department_name": "Pune Municipal Road Department",
         "governing_body_id": "...",
         "official_email": "roads@example.gov.in",
         "contact_number": "020-12345678"
       }
     ],
     "meta": {
       "count": 1,
       "governing_body_id": "..."
     }
   }
   ```
   *(Returns active departments for the selected `governing_body_id`; returns `items: []` if `governing_body_id` is omitted or no active department is registered.)*

---

## 7. Running Backend Tests

```powershell
python -m pytest backend/tests/test_citizen_module.py -v
```
