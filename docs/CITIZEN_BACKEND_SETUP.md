# SRAMS Citizen Backend Setup Guide

This guide explains how to configure and start the SRAMS Flask backend for Citizen Android application integration.

---

## 1. Prerequisites

- Python 3.11+ (with dependencies from `backend/requirements.txt`)
- Access to the Aiven MySQL database (`srams_db`) with the CA certificate (`ca.pem`)
- Citizen Database Module already applied (`backend/migrations/018_citizen_database_module.sql`)

> **Important:** The Android application must communicate with the database **exclusively through the Flask REST APIs**. Never embed MySQL credentials or `ca.pem` in the Android app.

---

## 2. Environment Variables (`.env`)

Copy `.env.example` at the repository root to `.env` (or `backend/.env`) and populate the required values. **Never commit `.env` or `ca.pem` to Git.**

### Required Backend Variables

| Variable | Description | Example / Placeholder |
| --- | --- | --- |
| `FLASK_ENV` | Runtime environment (`development` or `production`) | `development` |
| `FLASK_HOST` | Bind address (`127.0.0.1` local only, `0.0.0.0` for emulator/LAN) | `0.0.0.0` |
| `FLASK_PORT` | Backend listening port | `5000` |
| `SECRET_KEY` | Flask session signing key (also accepts `FLASK_SECRET_KEY` / `SRAMS_AUTH_SECRET`; required in production) | `replace_with_64_char_random_hex` |
| `SESSION_TTL_SECONDS` | Server-side session lifetime in seconds (default `28800` = 8 hours) | `28800` |
| `SESSION_COOKIE_SECURE` | Set `false` for local HTTP testing; `true` in HTTPS production | `false` |
| `DB_HOST` | Aiven MySQL hostname | `your_database_host` |
| `DB_PORT` | Aiven MySQL port | `your_database_port` |
| `DB_NAME` | Database name | `srams_db` |
| `DB_USER` | Runtime MySQL username (least-privilege app user) | `your_database_username` |
| `DB_PASSWORD` | Runtime MySQL password | `your_database_password` |
| `DB_SSL_CA` | Path to Aiven CA certificate bundle (required for MySQL) | `ca.pem` |
| `DB_MIGRATION_ENABLED` | Keep `false` during normal API startup | `false` |
| `SRAMS_AUTO_SCHEMA_BOOTSTRAP` | Keep `0` during normal API startup | `0` |

*(Alternatively, `DATABASE_URL=mysql+pymysql://user:pass@host:port/srams_db?charset=utf8mb4` may be set instead of `DB_HOST`/`DB_PORT`/`DB_NAME`/`DB_USER`/`DB_PASSWORD`, but `DB_SSL_CA` is still required for MySQL.)*

### Optional Storage, GIS, AI, and Web Frontend Variables

| Variable | Description | Default |
| --- | --- | --- |
| `INSPECTION_UPLOAD_DIR` | Base upload directory; Citizen attachments are stored in `<INSPECTION_UPLOAD_DIR>_citizen` | `backend/storage/inspections` |
| `GIS_PRIVACY_STORAGE_DIR` | Storage directory for privacy-processed images | `backend/storage/privacy` |
| `GIS_GPS_MAX_ACCURACY_M` | Max accepted GPS accuracy (metres) for road matching | `50` |
| `GIS_GPS_MATCH_MAX_DISTANCE_M` | Road segment matching radius (metres) | `35` |
| `GIS_DUPLICATE_RADIUS_M` | Duplicate complaint spatial check radius (metres) | `25` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated extra browser origins | `""` |
| `SRAMS_RATE_LIMIT_ENABLED` | Enable login/register rate limiting (`20/min` login, `30/min` register) | `true` |
| `SRAMS_AI_DAMAGE_ENABLED` | Enable YOLOv8 road damage detection (`true`/`false`) | `false` |
| `VITE_MAPTILER_API_KEY` | **Web React frontend only** (MapTiler tiles). Not needed by Android for Citizen APIs. | `""` |

---

## 3. Aiven MySQL Connection & SSL

The backend enforces strict TLS verification for MySQL via `backend/app/config.py`:

- `ssl_ca`: Loaded from `DB_SSL_CA`
- `ssl_verify_cert`: `True`
- `ssl_verify_identity`: `True`

Obtain the Aiven `ca.pem` and runtime credentials (`DB_HOST`, `DB_PORT`, `DB_NAME=srams_db`, `DB_USER`, `DB_PASSWORD`) securely from the project owner and place `ca.pem` at the path configured in `DB_SSL_CA`.

Verify the database tables exist (without modifying data):
- `citizens`
- `citizen_sessions`
- `citizen_reports`
- `citizen_report_attachments`
- `citizen_report_status_history`
- `citizen_report_comments`
- `citizen_notifications`
- `ai_detection_results`
- `image_privacy_records`

---

## 4. Starting the Backend

From the repository root (`D:\SRAMS-checkpoint`):

```powershell
# For local + Android Emulator / LAN device testing, set FLASK_HOST=0.0.0.0 in .env
python backend/run.py
```

Verify the server is running:

```powershell
curl http://127.0.0.1:5000/api/locations/health
# Expected: {"status":"ok"}
```

---

## 5. Android Network & Firewall Setup

### Android Emulator
- Base URL: `http://10.0.2.2:5000/`
- `10.0.2.2` routes to `127.0.0.1` on the host PC.
- Backend must run with `FLASK_HOST=0.0.0.0` (or `127.0.0.1` for emulator-only, though `0.0.0.0` works for both).

### Physical Android Device (Same Wi-Fi / LAN)
1. Set `FLASK_HOST=0.0.0.0` in `.env` and restart `python backend/run.py`.
2. Find the PC's LAN IPv4 address (`ipconfig` on Windows, e.g., `192.168.1.42`).
3. Allow inbound TCP port `5000` in Windows Defender Firewall (Private network).
4. Set the Android app base URL to `http://<PC_LAN_IP>:5000/`.
5. For Android 9+ (API 28+) local HTTP testing, ensure the Android app's `network_security_config.xml` permits cleartext traffic only for local/emulator debug builds.

### Production Deployment
- Serve Flask behind HTTPS (e.g., Nginx/Gunicorn/reverse proxy).
- Set `FLASK_ENV=production` and `SESSION_COOKIE_SECURE=true`.
- Android production builds must use `https://` only (no cleartext HTTP).
