# SRAMS — Smart Road Asset & Maintenance Management System

SRAMS is a pan-India geographical road-asset intelligence platform powered by a shared **Flask + MySQL 8.0** backend and the standalone cross-platform **`srams-gis`** SDK/workspace:

- **External Basemap Coverage (Pan-India):** Hosted OSM-derived raster tiles (`MapTiler Cloud` primary when `VITE_MAPTILER_API_KEY` is configured in `.env.local` / `.env`, with bounded runtime automatic fallback to `OpenStreetMap` tiles on missing key or tile errors).
- **Local SRAMS Road Intelligence (Pune Municipal Corporation Activated):** `132,307` segmented road records (`7,045.356 km`), `5,670` OSM multilingual/highway metadata rows (`NH 48`, `FC Road`, `JM Road`, Marathi names), Mapbox Vector Tiles (`/api/v1/gis/tiles/{z}/{x}/{y}.mvt`), and `7,719` Indian administrative regions in `srams_db` with large InnoDB spatial tablespaces on `D:\SRAMS_MYSQL_DATA`.
- **Standalone Cross-Platform GIS Product (`srams-gis/`):** Independent TS contracts + framework-agnostic core + embeddable React workspace (`examples/host-consumer/` verified) + standalone Vite demo (`http://127.0.0.1:5174`) + native Kotlin SDK (`kotlin/`) + native Android reference app (`android-app/`).
- **Role Workflows & Privacy Transparency:**
  - **Department Administration (`/admin/login`, `/admin/register`)**: Genuine MySQL-backed auth (`departments` / `administrators`), server-enforced JTI logout revocation, Civil Engineer provisioning/deactivation, engineer assignment, and maintenance oversight queue.
  - **Municipal Civil Engineers (`/engineer/login`)**: Provisioned by their municipality's Administrator; perform jurisdiction-enforced field road condition inspections (`green` / `yellow` / `red`) with optional sanitized photo evidence, repair scheduling, and status updates.
  - **Citizens (`/gis`)**: Public national map navigation, location-aware road corridor search, inspection viewing, and anonymous geotagged defect reporting (`POST /api/v1/reports` with `issue_type` & proximity clustering). Uploaded citizen and inspection photos undergo EXIF stripping + OpenCV Haar face/profile & morphological license-plate blurring with fail-closed raw isolation.

---

## 1. Local Configuration

1. **Backend Database & Secrets (External):** `backend/app/config.py` loads `D:\Siddhant_SY_VIT\EDI_1\env\.env` (`override=False`) without storing credentials inside the repository. Keep `backend/.env.example` blank.
2. **Frontend External Map Tiles (`.env.local` or `.env`):**

```env
VITE_GIS_TILE_PROVIDER=maptiler
VITE_MAPTILER_API_KEY=your_maptiler_browser_key
VITE_GIS_TILE_URL_TEMPLATE=
VITE_GIS_TILE_ATTRIBUTION=
VITE_GIS_TILE_MAX_ZOOM=20
```

Restrict any MapTiler browser key by HTTP Referer/Origin (`http://127.0.0.1:5173/*`, `http://127.0.0.1:5174/*`, `http://127.0.0.1:5000/*`). Do not bulk-download or offline-cache tiles from public OpenStreetMap tile servers.

---

## 2. Running Locally

Open three terminals (never commit secrets or push `.env`):

```powershell
# 1. Flask + MySQL API Server (http://127.0.0.1:5000)
Set-Location D:\Siddhant_SY_VIT\EDI_1\SRAMS-main\SRAMS-main\backend
..\.venv\Scripts\python.exe run.py

# 2. Main SRAMS Web Portal (http://127.0.0.1:5173)
Set-Location D:\Siddhant_SY_VIT\EDI_1\SRAMS-main\SRAMS-main
npm.cmd run dev -- --host 127.0.0.1

# 3. Standalone srams-gis Demo (http://127.0.0.1:5174)
Set-Location D:\Siddhant_SY_VIT\EDI_1\SRAMS-main\SRAMS-main\srams-gis
npm.cmd run dev
```

---

## 3. Running Tests & Builds

```powershell
# Backend tests
Set-Location D:\Siddhant_SY_VIT\EDI_1\SRAMS-main\SRAMS-main\backend
..\.venv\Scripts\python.exe -m pytest -v

# Standalone srams-gis tests + demo/library builds + Kotlin JVM SDK tests
Set-Location D:\Siddhant_SY_VIT\EDI_1\SRAMS-main\SRAMS-main\srams-gis
npm.cmd test
npm.cmd run build
npm.cmd run build:lib
npm.cmd run test:host
npm.cmd run test:kotlin

# Main SRAMS frontend tests + production build
Set-Location D:\Siddhant_SY_VIT\EDI_1\SRAMS-main\SRAMS-main
node --test src/__tests__/gisFrontend.test.mjs
npm.cmd run build
```

---

## 4. Android Studio / Gradle Procedure (`srams-gis/kotlin` & `srams-gis/android-app`)

1. Ensure JDK 17 (`JAVA_HOME`) is installed (already present on this workstation).
2. Run pure Kotlin SDK + `MapLibreSramsAdapter` JVM tests via `cd srams-gis && npm.cmd run test:kotlin` (uses Gradle 9.2.0).
3. To build & run the native Android app in `srams-gis/android-app` (requires Android SDK Platform 35 / `ANDROID_HOME`, not pre-installed on this workstation):
   - Install Android Studio + Android SDK Platform 35 + Build-Tools (`ANDROID_HOME`).
   - Open `srams-gis/android-app` in Android Studio (it directly compiles `srams-gis/kotlin/src/main/kotlin` with MapLibre Native Android `org.maplibre.gl:android-sdk:11.6.1` and `FusedLocationProviderClient`), configure `SRAMS_API_BASE_URL`, and run `gradle :app:assembleDebug`.
