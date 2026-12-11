# SRAMS Citizen API Reference

All endpoints below are verified against `backend/app/routes/citizen_auth_routes.py`, `backend/app/routes/citizen_routes.py`, `backend/app/routes/department_routes.py`, and `backend/app/routes/location_routes.py`.

- **Authentication:** Cookie-based Flask session (`srams_admin_session`, `HttpOnly`, storing `csid`)
- **CSRF Header:** `X-CSRF-Token: <csrf_token>` required on all `POST`, `PUT`, `PATCH`, `DELETE` requests (except `POST /api/citizen/auth/register` and `POST /api/citizen/auth/login`)
- **Content-Type:** `application/json` (except `POST /api/citizen/complaints` and `POST /api/citizen/complaints/{report_id}/attachments`, which accept `multipart/form-data`)

---

## Summary Table

| Group | Method | Path | Auth | CSRF |
| --- | --- | --- | --- | --- |
| Auth | `POST` | `/api/citizen/auth/register` | No | No |
| Auth | `POST` | `/api/citizen/auth/login` | No | No |
| Auth | `GET` | `/api/citizen/auth/me` | Yes | No |
| Auth | `POST` | `/api/citizen/auth/logout` | Optional | Yes (if session active) |
| Profile | `GET` | `/api/citizen/profile` | Yes | No |
| Profile | `PUT` | `/api/citizen/profile` | Yes | Yes |
| Profile | `PUT` | `/api/citizen/profile/password` | Yes | Yes |
| Profile | `PATCH` | `/api/citizen/profile/status` | Yes | Yes |
| Complaints | `POST` | `/api/citizen/complaints` | Yes | Yes |
| Complaints | `GET` | `/api/citizen/complaints` | Yes | No |
| Complaints | `GET` | `/api/citizen/complaints/{report_id}` | Yes | No |
| Attachments | `POST` | `/api/citizen/complaints/{report_id}/attachments` | Yes | Yes |
| Attachments | `GET` | `/api/citizen/complaints/{report_id}/attachments/{attachment_id}` | Yes | No |
| History | `GET` | `/api/citizen/complaints/{report_id}/history` | Yes | No |
| Comments | `GET` | `/api/citizen/complaints/{report_id}/comments` | Yes | No |
| Comments | `POST` | `/api/citizen/complaints/{report_id}/comments` | Yes | Yes |
| Notifications | `GET` | `/api/citizen/notifications` | Yes | No |
| Notifications | `POST` | `/api/citizen/notifications/{notification_id}/read` | Yes | Yes |
| Notifications | `POST` | `/api/citizen/notifications/read-all` | Yes | Yes |
| Directory | `GET` | `/api/locations/health` | No | No |
| Directory | `GET` | `/api/locations/states` | No | No |
| Directory | `GET` | `/api/locations/districts?state_id=...` | No | No |
| Directory | `GET` | `/api/locations/subdistricts?district_id=...` | No | No |
| Directory | `GET` | `/api/locations/body-types` | No | No |
| Directory | `GET` | `/api/locations/bodies?district_id=...&type=...` | No | No |
| Directory | `GET` | `/api/departments?governing_body_id=...` | No | No |

---

## Standard Error Format

All Citizen API errors return `Cache-Control: no-store` and:

```json
{
  "success": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "Concise user-facing message.",
    "fields": {
      "field_name": "Field-specific validation message."
    }
  }
}
```

- Auth/session endpoints (`/api/citizen/auth/*` and `401`/`403` from `@require_citizen_auth`) also include `"authenticated": false`.
- `fields` is omitted when there are no field-level errors.

### Error Codes

| HTTP | `error.code` | Cause |
| --- | --- | --- |
| `400` | `INVALID_REQUEST` | Malformed or missing JSON body |
| `400` | `VALIDATION_ERROR` | Invalid fields, invalid coordinates, empty/invalid image, >5 MB file, >10 attachments |
| `401` | `INVALID_CREDENTIALS` | Wrong email or password |
| `401` | `UNAUTHORIZED` | Missing, expired, or revoked `csid` session |
| `403` | `ACCOUNT_DISABLED` | Citizen account status is `DISABLED` |
| `403` | `CSRF_INVALID` | Missing/invalid `X-CSRF-Token` or disallowed browser `Origin` |
| `403` | `FORBIDDEN_ORIGIN` | Browser `Origin` header not in `allowed_origins` |
| `403` | `FORBIDDEN` | Accessing another citizen's complaint, attachment, or notification |
| `404` | `NOT_FOUND` | Complaint, attachment, or notification not found |
| `405` | `METHOD_NOT_ALLOWED` | Unsupported HTTP method for `/api/*` |
| `409` | `EMAIL_ALREADY_REGISTERED` | Email already exists during registration |
| `413` | `INVALID_REQUEST` | Request exceeds `MAX_CONTENT_LENGTH` (32 MB) |
| `429` | `RATE_LIMIT_EXCEEDED` | Rate limit exceeded (`Retry-After` header included) |
| `500` | `REGISTRATION_FAILED` / `AUTHENTICATION_FAILED` / `SESSION_CHECK_FAILED` / `COMPLAINT_SUBMIT_FAILED` | Unexpected server error |
| `503` | `SERVICE_UNAVAILABLE` | Database temporarily unavailable |

---

## Enumerations

- **`account_status`:** `ACTIVE`, `DISABLED`
- **`category`:** `pothole`, `crack`, `waterlogging`, `surface_damage`, `shoulder_erosion`, `drainage_blockage`, `signage_hazard`, `other`
- **`complaint_status`:** `SUBMITTED`, `UNDER_REVIEW`, `ASSIGNED`, `IN_PROGRESS`, `RESOLVED`, `REJECTED`
- **`matching_status`:** `matched`, `unmatched_low_accuracy`, `unmatched_no_road`, `unmatched`
- **`privacy_status`:** `not_applicable`, `pending`, `pending_manual_review`, `redacted`, `clean`, `failed`
- **Allowed image formats:** `.jpg`, `.jpeg`, `.png`, `.webp` (`image/jpeg`, `image/png`, `image/webp`), max `5 MB` per file, max `10` attachments per complaint.

*(See [CITIZEN_ANDROID_API_INTEGRATION.md](CITIZEN_ANDROID_API_INTEGRATION.md) for full request/response examples for every endpoint.)*
