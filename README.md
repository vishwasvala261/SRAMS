# SRAMS — Smart Road Asset & Maintenance Management System

SRAMS combines a municipal road inventory, citizen damage reports, engineer inspections, maintenance tracking, GIS maps, and optional AI-assisted damage detection.

## What is included

- Flask API for department/admin/engineer workflows, citizen reports, assignments, inspections, GIS search, road segments, vector tiles, and assessments.
- React/Vite web application for public, administrative, and engineer workflows.
- Shared GIS TypeScript/React components and Kotlin SDK.
- Android citizen reporting source under srams-gis/android-app.
- MySQL migration SQL 001 through 017, backend tests, frontend tests, GIS pilot data, and handover evidence.

The frontend is at the repository root; there is no separate frontend directory.

## Repository layout

    backend/              Flask application, migrations, tests, GIS and AI services
    src/                  React pages and components
    public/               Static frontend assets
    srams-gis/             Shared GIS modules, Kotlin SDK, Android app
    scripts/               Setup, start, stop and verification scripts
    CODEX_HANDOVER/        Audits and implementation reports
    backend/app/gis/data/  Pune pilot and local directory data
    backend/ai_models/     Metadata and model setup notes; weights are not bundled

## Tested toolchain and prerequisites

This release was assembled on Windows with Python 3.14.3, Node.js 24.19.0, npm 11.17.0, JDK 17.0.20, and Gradle 9.2.0 for the Kotlin SDK. The backend and frontend need Windows, PowerShell 5.1+, Python 3.14.x, Node.js 20+ and npm. Android builds additionally require JDK 17, Android SDK Platform 35 and Build Tools 35.0.0.

The Android SDK was not installed during release validation, so no APK build is claimed. Android/Kotlin sources and Gradle wrapper configuration are included; see the Android section.

## Download and install

For a ZIP download, use the Code menu on the new-main branch and extract it. From the extracted repository root, run:

    powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1

The setup script checks Windows, PowerShell, Python, Node/npm, disk space, Java and Android SDK; creates a local .venv; installs backend requirements and frontend packages from package-lock.json; creates local storage folders; creates .env from .env.example only if it does not exist; builds the frontend; and runs non-database verification.

For optional Playwright browser tests:

    powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1 -InstallPlaywrightBrowser

Setup never runs a database migration, creates production tables, imports OSM data, or downloads model weights. It does not overwrite an existing .env.

## Configure the database

Edit the root .env created by setup. Set either DATABASE_URL or DB_HOST, DB_PORT, DB_NAME, DB_USER and DB_PASSWORD. MySQL requires DB_SSL_CA to point to a valid CA certificate file. The backend enforces certificate and hostname verification. Obtain the certificate from your database provider; the release does not contain a personal certificate or credentials.

The application does not silently fall back to local MySQL. Leave DB fields blank until you have chosen a database. For a local SQLite test, use an explicit SQLite DATABASE_URL; spatial GIS functionality requires MySQL spatial support.

SRAMS_AUTO_SCHEMA_BOOTSTRAP=0 and DB_MIGRATION_ENABLED=false are the defaults. Startup performs only a read-only SELECT 1 database connectivity check. It does not apply migrations. Review and back up a database before applying the numbered SQL files under backend/migrations.

## Start and stop

After filling the database settings in .env:

    powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1

The launcher checks dependencies, the configured database, TLS settings, and local ports. It starts Flask and the Vite development server on loopback, then reports ready only after both health checks pass.

    powershell -ExecutionPolicy Bypass -File .\scripts\stop.ps1

The stop script terminates only the Python and Node processes recorded by the SRAMS launcher and verifies their project path and start time.

## Frontend

Install and build:

    npm ci
    npm run build

For local development, scripts/start.ps1 runs the Vite server at http://127.0.0.1:5173 and Flask at http://127.0.0.1:5000. MapTiler tiles need a user-owned VITE_MAPTILER_API_KEY. Restrict provider keys to the required origins.

## Backend and tests

Setup installs backend dependencies into .venv. Run the backend suite:

    .\.venv\Scripts\python.exe -m pytest backend\tests -q -W ignore::DeprecationWarning

Run JavaScript tests:

    node --test srams-gis\tests\contracts.test.mjs srams-gis\tests\core.test.mjs srams-gis\tests\react.test.mjs tests\roadSearch.test.mjs src\__tests__\gisFrontend.test.mjs

The isolated E2E backend runner uses a temporary SQLite database. Do not point its test-only variables at a production database.

## GIS and OSM

The included Pune boundary and southern Pune candidate inventory are pilot/reference data, not a complete authoritative municipal asset register. OSM-derived road records carry OpenStreetMap attribution and ODbL obligations; see THIRD_PARTY_NOTICES.md. No OSM/Overpass requests, bulk data downloads, imports, or database backfills happen during setup or startup.

Optional external service configuration uses OHSOME_API_URL / OHSOME_API_KEY and GIS_OSM_HOSTED_BASE_URL / GIS_OSM_HOSTED_API_KEY. Keep provider keys server-side. No real key is included. Do not enable public Overpass fallback for production.

## AI model

Model weights and the RDD showcase image are excluded from this release because the project license and image redistribution terms have not been resolved. No dummy model is included and setup does not download one. The model card and user-supplied asset requirements are documented in backend/ai_models/README.md. Without a compatible authorized model, AI inference reports unavailable; other application features remain usable.

## Android and Kotlin

Open srams-gis/android-app in Android Studio with JDK 17, Android SDK Platform 35, and Build Tools 35.0.0. The Android build command is:

    .\srams-gis\android-app\gradlew.bat :app:assembleDebug

The shared Kotlin SDK check is:

    powershell -ExecutionPolicy Bypass -File .\srams-gis\scripts\verify-kotlin.ps1

The Android app has not been built here because the Android SDK is unavailable. Set the app API base URL for the target backend before running on a device or emulator. Use 10.0.2.2:5000 from the Android emulator.

## Security and license

Never commit .env, credentials, CA/private keys, local database files, uploaded evidence, or user-supplied model files. Review .gitignore before adding local assets. No license has been selected for the SRAMS project; third-party notices are in THIRD_PARTY_NOTICES.md. Do not assume that project source is licensed for reuse.

## Current limitations

- No production database or database dump is included.
- No live Aiven workflow was run during release validation.
- Pune GIS data is a pilot; national road inventory requires a separately authorized import.
- AI weights/sample image are not bundled.
- Android source is included, but APK compilation needs Android SDK 35.
- External MySQL, MapTiler, LGD, OHSOME, and hosted Overpass credentials are user supplied.
- Setup and startup require a user-configured database for full API operation.

## Credits

See THIRD_PARTY_NOTICES.md for OpenStreetMap, Pune boundary, LGD, Ultralytics, RDD2022, Gradle, and dependency notices.
