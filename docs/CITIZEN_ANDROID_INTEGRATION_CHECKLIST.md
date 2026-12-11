# Citizen Android Integration Checklist

Use this checklist to verify every Citizen integration milestone against the SRAMS Flask backend.

---

## 1. Environment & Connectivity
- [ ] Backend `.env` configured with Aiven MySQL credentials (`DB_HOST`, `DB_PORT`, `DB_NAME=srams_db`, `DB_USER`, `DB_PASSWORD`, `DB_SSL_CA`), `SECRET_KEY`, `FLASK_HOST=0.0.0.0`, `FLASK_PORT=5000`, and `SESSION_COOKIE_SECURE=false` (local HTTP).
- [ ] Backend started with `python backend/run.py` and reachable at `GET /api/locations/health` (`{"status":"ok"}`).
- [ ] Android `BASE_URL` is configurable (not hardcoded):
  - Emulator: `http://10.0.2.2:5000/`
  - Physical device: `http://<PC_LAN_IP>:5000/`
  - Production: `https://<production-domain>/`

## 2. Networking, Cookies & CSRF (OkHttp)
- [ ] OkHttp client uses a persistent `CookieJar` that retains the `srams_admin_session` cookie across requests.
- [ ] App stores the `csrf_token` returned in JSON from `POST /api/citizen/auth/register`, `POST /api/citizen/auth/login`, and `GET /api/citizen/auth/me`.
- [ ] App attaches `X-CSRF-Token: <csrf_token>` header on all `POST`, `PUT`, `PATCH`, and `DELETE` requests.
- [ ] Native OkHttp requests do **not** send a spoofed browser `Origin` header.

## 3. Authentication & Profile
- [ ] **Register:** `POST /api/citizen/auth/register` (`full_name`, `email`, `mobile_number`, `password`) -> `201`, stores `csrf_token` & session cookie.
- [ ] **Login:** `POST /api/citizen/auth/login` (`email`, `password`) -> `200`, stores `csrf_token` & session cookie.
- [ ] **Session Check:** `GET /api/citizen/auth/me` on app launch -> `200` refreshes `csrf_token` & `citizen`; `401` redirects to login.
- [ ] **Logout:** `POST /api/citizen/auth/logout` (with `X-CSRF-Token`) -> `200`, clears local cookie jar and stored `csrf_token`.
- [ ] **Get Profile:** `GET /api/citizen/profile` -> `200`.
- [ ] **Update Profile:** `PUT /api/citizen/profile` (`full_name`, `mobile_number`) with `X-CSRF-Token` -> `200`.
- [ ] **Change Password:** `PUT /api/citizen/profile/password` (`current_password`, `new_password`) with `X-CSRF-Token` -> `200`.
- [ ] **Disable Account:** `PATCH /api/citizen/profile/status` (`{"account_status":"DISABLED"}`) with `X-CSRF-Token` -> `200`, clears local session.

## 4. Complaints, Multi-Photo Upload & GIS Matching
- [ ] **Submit Complaint:** `POST /api/citizen/complaints` (`multipart/form-data` with `title`, `category`, `description`, `latitude`, `longitude`, optional `location_accuracy_m`, and multiple `photographs` parts) with `X-CSRF-Token` -> `201`.
- [ ] Image validation handled client-side and server-side (`.jpg`, `.jpeg`, `.png`, `.webp`; max 5 MB per image; max 10 images per complaint).
- [ ] Complaint response displays GIS road-matching fields (`matching_status`, `road_id`, `segment_id`, `road_name`, `match_distance_m`) and gracefully handles `"unmatched"` (`road_id: null`, `segment_id: null`).
- [ ] **List Complaints:** `GET /api/citizen/complaints` (optional `?status=SUBMITTED|UNDER_REVIEW|ASSIGNED|IN_PROGRESS|RESOLVED|REJECTED`) -> `200`.
- [ ] **Complaint Detail:** `GET /api/citizen/complaints/{report_id}` -> `200` (includes `attachments`, `status_history`, `comments`, `ai_detections`).
- [ ] **Additional Photos:** `POST /api/citizen/complaints/{report_id}/attachments` (`multipart/form-data` with `attachments` or `photographs`) with `X-CSRF-Token` -> `200`.
- [ ] **Load Protected Photo:** `GET /api/citizen/complaints/{report_id}/attachments/{attachment_id}` using the same authenticated OkHttp `CookieJar` client (never an unauthenticated image loader).

## 5. History, Comments & Notifications
- [ ] **Status History:** `GET /api/citizen/complaints/{report_id}/history` -> `200`.
- [ ] **List Comments:** `GET /api/citizen/complaints/{report_id}/comments` -> `200`.
- [ ] **Post Comment:** `POST /api/citizen/complaints/{report_id}/comments` (`{"message": "..."}`) with `X-CSRF-Token` -> `201`.
- [ ] **List Notifications:** `GET /api/citizen/notifications` -> `200` (reads `notifications` and `unread_count`).
- [ ] **Mark Notification Read:** `POST /api/citizen/notifications/{notification_id}/read` with `X-CSRF-Token` -> `200`.
- [ ] **Mark All Read:** `POST /api/citizen/notifications/read-all` with `X-CSRF-Token` -> `200`.

## 6. Department & Location Lookup
- [ ] **States:** `GET /api/locations/states` -> `200`.
- [ ] **Districts:** `GET /api/locations/districts?state_id=...` -> `200`.
- [ ] **Body Types:** `GET /api/locations/body-types` -> `200`.
- [ ] **Governing Bodies:** `GET /api/locations/bodies?district_id=...&type=...` -> `200`.
- [ ] **Departments:** `GET /api/departments?governing_body_id=...` -> `200`.

## 7. Error Handling
- [ ] `400` (`VALIDATION_ERROR`, `INVALID_REQUEST`): display `error.message` and highlight `error.fields`.
- [ ] `401` (`UNAUTHORIZED`, `INVALID_CREDENTIALS`): prompt re-login on session expiry.
- [ ] `403` (`CSRF_INVALID`, `ACCOUNT_DISABLED`, `FORBIDDEN`): handle disabled account / refresh CSRF via `/api/citizen/auth/me`.
- [ ] `409` (`EMAIL_ALREADY_REGISTERED`): show duplicate email message.
- [ ] `413` (`INVALID_REQUEST`): show payload-too-large message.
- [ ] `429` (`RATE_LIMIT_EXCEEDED`): respect `Retry-After` header.
