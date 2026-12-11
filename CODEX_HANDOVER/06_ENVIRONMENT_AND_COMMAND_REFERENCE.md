# 06 — Environment & Command Reference

---

## 1. Verified Host Toolchain & Paths

| Component | Version / Exact Path | Notes |
|---|---|---|
| Operating System | Windows (PowerShell `5.1`) | Avoid `&&` / POSIX shell assumptions cleanly in scripts |
| Active Project Directory | `<EDI_1>\SRAMS-main-final\SRAMS-main` | No `.git` directory |
| Untouched Original Snapshot | `<EDI_1>\SRAMS-main-final\SRAMS-main-orig-backup` | Keep read-only baseline |
| Active Python Interpreter | `<EDI_1>\tmp_yolo_venv\Scripts\python.exe` (`Python 3.14.3`) | Full stack: `Flask 3.1.3`, `SQLAlchemy 2.0.59`, `PyMySQL 1.2.4`, `pytest 9.2.0`, `shapely 2.2.0`, `pyproj 3.8.0`, `mapbox-vector-tile 2.2.0`, `opencv-python-headless 4.14.0.94`, `Pillow 13.0.0`, `numpy 2.5.5`, `torch 2.15.0`, `torchvision 0.29.2`, `ultralytics 8.4.233`, `onnxruntime 1.32.0` |
| Node.js & npm | `v24.19.0` / `11.17.0` | Root `node_modules/` installed; Vite `6.4.6` |
| Java & Gradle | OpenJDK `17.0.20.1` / Gradle `9.2.0` | Used by `srams-gis/scripts/verify-kotlin.ps1` |
| Android SDK (`ANDROID_HOME`) | **Not installed** | Blocks `:android-app` APK build on this workstation (`compileSdk 35` needed) |
| MySQL Server | MySQL `8.0.46` on `127.0.0.1:3306` | Schema `srams_db`; InnoDB external tablespaces on `<configured-external-tablespace>\srams_db` |
| Pre-Trained YOLOv8 Weights | `backend/ai_models/rdd2022_yolov8s.pt` (`22.5 MB`) + `rdd2022_yolov8s.meta.json` | Sample image `rdd2022_showcase.jpg` alongside weights |

---

## 2. Environment Variables (`<EDI_1>\env\.env` — Names Only, Values Redacted)

* **Configured (non-empty) in `<EDI_1>\env\.env`:**
  * `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_MIGRATION_ENABLED`
  * `FLASK_HOST`, `FLASK_PORT`
  * `GIS_MYSQL_DATA_DIRECTORY`
  * `LGD_CACHE_TTL_SECONDS`, `LGD_HTTP_TIMEOUT_SECONDS`, `LGD_INDEX_API_BASE_URL`, `MAHARASHTRA_LGD_API_BASE_URL`
* **Defined but empty in `<EDI_1>\env\.env`:**
  * `CORS_ALLOWED_ORIGINS`, `LGD_NAPIX_BASE_URL`, `LGD_NAPIX_CONSUMER_KEY`, `LGD_NAPIX_SECRET_KEY`
* **Supported Optional App Config Env Vars (`backend/app/config.py`):**
  * Auth/Security: `SECRET_KEY`, `FLASK_SECRET_KEY`, `SRAMS_AUTH_SECRET`, `FLASK_ENV`, `SESSION_COOKIE_SECURE`, `SESSION_TTL_SECONDS`, `SRAMS_RATE_LIMIT_ENABLED`, `SRAMS_RESTRICT_ADMIN_REGISTRATION`, `SRAMS_REGISTRATION_BOOTSTRAP_TOKEN`
  * Startup/DB: `DATABASE_URL`, `DB_SSL_CA`, `DB_MIGRATION_URL`, `DB_MIGRATION_*`, `SRAMS_AUTO_SCHEMA_BOOTSTRAP` (set `"0"` to disable startup auto-DDL!), `DISABLE_SQLALCHEMY_CEXT_RUNTIME` (`"1"` auto-set on `win32`)
  * GIS/AI: `GIS_DATA_DIR`, `GIS_PBF_PATH`, `GIS_PBF_URL`, `GIS_MAX_SEGMENT_LENGTH_M`, `GIS_TILE_CACHE_SECONDS`, `GIS_PRIVACY_STORAGE_DIR`, `GIS_GPS_MAX_ACCURACY_M`, `GIS_GPS_MATCH_MAX_DISTANCE_M`, `GIS_DUPLICATE_RADIUS_M`, `SRAMS_AI_DAMAGE_ENABLED`, `SRAMS_AI_MODEL_PATH`, `SRAMS_AI_CONF_THRESHOLD`, `SRAMS_AI_IOU_THRESHOLD`, `VITE_DEV_ORIGIN`, `ROAD_LOOKUP_API_URL`

---

## 3. Exact Build, Test & Run Commands (PowerShell 5.1)

### Run Complete Backend Pytest Suite
```powershell
cd <EDI_1>\SRAMS-main-final\SRAMS-main\backend
<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m pytest -q -W ignore::DeprecationWarning
```

### Build & Test Frontend Web + Shared GIS JS Package
```powershell
cd <EDI_1>\SRAMS-main-final\SRAMS-main
npm run build
node --test srams-gis\tests\contracts.test.mjs srams-gis\tests\core.test.mjs srams-gis\tests\react.test.mjs tests\roadSearch.test.mjs src\__tests__\gisFrontend.test.mjs
```

### Compile & Test Kotlin Shared GIS SDK (JVM)
```powershell
powershell -ExecutionPolicy Bypass -File <EDI_1>\SRAMS-main-final\SRAMS-main\srams-gis\scripts\verify-kotlin.ps1
```

### Start Flask Backend (Safe Read-Only Mode Before DB Migrations)
```powershell
cd <EDI_1>\SRAMS-main-final\SRAMS-main\backend
$env:SRAMS_AUTO_SCHEMA_BOOTSTRAP = "0"
<EDI_1>\tmp_yolo_venv\Scripts\python.exe run.py
```

### Start Vite Dev Server (Optional Dev Mode — Proxies `/api` -> `127.0.0.1:5000`)
```powershell
cd <EDI_1>\SRAMS-main-final\SRAMS-main
npm run dev
```

### Read-Only DB Inspection & Backfill Dry-Run
```powershell
cd <EDI_1>\SRAMS-main-final\SRAMS-main\backend
<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m app.gis.cli status
<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m app.gis.cli backfill-corridors --dry-run
```

### Pre-Approved MySQL Backup & Backfill Apply (Execute Only When Ready Per Plan)
```powershell
# 1. Backup DB to <backup-directory> before running approved SQL migrations
New-Item -ItemType Directory -Force -Path <backup-directory>
# 2. Apply approved SQL (002-008, 014, 015 + convert 4 empty auth tables to utf8mb4_unicode_ci)
# 3. Run parent corridor backfill (links 132,307 Pune segments across 53,574 ways)
cd <EDI_1>\SRAMS-main-final\SRAMS-main\backend
<EDI_1>\tmp_yolo_venv\Scripts\python.exe -m app.gis.cli backfill-corridors --apply
```
