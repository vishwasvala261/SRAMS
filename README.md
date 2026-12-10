# SRAMS — Smart Road Asset & Maintenance Management System

SRAMS is a full-stack road infrastructure inspection, GIS mapping, and maintenance management platform built with React/Vite, Flask, SQLAlchemy/MySQL, Leaflet/MVT vector tiles, and an Android GIS/reporting module.

---

## 1. Architecture & Modules

- **Frontend (`src/`)**: React 18 + Vite 6 SPA with Public Homepage, Administration Portal (`/admin/*`), and Civil Engineer Portal (`/engineer/*`).
- **Backend (`backend/`)**: Flask REST API with SQLAlchemy 2.x, MySQL (local or Aiven Cloud MySQL with SSL), cookie + CSRF session authentication for Admin and Engineer portals, and GIS vector tile serving.
- **GIS (`backend/app/gis/`, `srams-gis/`)**: Mapbox Vector Tiles (MVT) generation, road corridor search, assessment & duplicate report matching, and pilot GeoJSON/CSV road datasets.
- **Android (`srams-gis/android-app/`, `srams-gis/kotlin/`)**: Kotlin Android application and GIS SDK module (`com.srams.android`, `com.srams.gis`).

---

## 2. Technology Stack

- **Frontend**: React 18.3, Vite 6.0, Bootstrap 5.3, Leaflet 1.9, `leaflet.vectorgrid`, `react-leaflet`
- **Backend**: Python 3.11+, Flask, SQLAlchemy 2.x, PyMySQL, Mapbox Vector Tile, Shapely, Pillow
- **Database**: MySQL 8.0+ (local or Aiven Cloud MySQL with SSL)
- **Android**: Kotlin, Gradle (Kotlin DSL)

---

## 3. Repository Structure

```text
SRAMS-main/
├── backend/
│   ├── app/
│   │   ├── gis/            # GIS importer, MVT service, search normalizer, assessment
│   │   ├── models/         # SQLAlchemy models (department, admin, engineer, inspection, gis)
│   │   ├── routes/         # Flask blueprints (auth, departments, engineer, inspection, gis, etc.)
│   │   ├── services/       # Business logic services
│   │   ├── utils/          # Session manager, security, helpers
│   │   ├── config.py       # Env-driven configuration (MySQL, SSL, CORS, upload limits)
│   │   └── database.py     # SQLAlchemy engine & session factory
│   ├── migrations/         # Ordered SQL migrations (001 through 015)
│   ├── tests/              # Pytest suite
│   ├── .env.example        # Environment variable template
│   ├── init_db.py          # Database initialization & migration runner
│   ├── requirements.txt    # Python dependencies
│   └── run.py              # Flask development server entrypoint
├── src/
│   ├── components/         # Shared, admin, engineer, and inspection UI components
│   ├── context/            # AuthContext
│   ├── pages/              # HomePage, Admin*, Engineer* pages
│   ├── services/           # API client modules (authService, inspectionService, gisService, etc.)
│   └── utils/              # Navigation and road search helpers
├── srams-gis/
│   ├── android-app/        # Android citizen reporting app (Kotlin/Gradle)
│   ├── kotlin/             # Shared Kotlin GIS SDK
│   ├── core/               # TypeScript GIS client
│   └── react/              # React GIS components
├── package.json            # Frontend dependencies & scripts
├── vite.config.js          # Vite configuration
└── README.md               # This file
```

---

## 4. Prerequisites

- **Node.js** 18+ and **npm**
- **Python** 3.11+ and **pip**
- **MySQL** 8.0+ (local instance or Aiven Cloud MySQL)
- **Android Studio / JDK 17+** (only required for `srams-gis/android-app` and `srams-gis/kotlin`)

---

## 5. Getting Started (For New Teammates)

### 1. Clone the repository
```bash
git clone https://github.com/vishwasvala261/SRAMS.git
cd SRAMS
```

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `backend/.env.example` to `backend/.env` and fill in your values (never commit `backend/.env` or `ca.pem`):
```bash
cp .env.example .env
```
Key variables in `backend/.env`:
- `SECRET_KEY`: Generate with `python -c "import secrets; print(secrets.token_hex(32))"`
- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`: MySQL connection details (`srams_db`).
- `DB_SSL_CA`: Path to your Aiven `ca.pem` certificate if using Aiven MySQL SSL (keep `ca.pem` untracked).
- `CORS_ALLOWED_ORIGINS`: Comma-separated extra origins if needed (default allows `http://localhost:5173` and `http://127.0.0.1:5173`).

### 4. Initialize the Database
```bash
cd backend
python init_db.py
```

### 5. Start the Backend Server
```bash
cd backend
python run.py
```
The Flask API runs at `http://127.0.0.1:5000` by default.

### 6. Frontend Setup & Startup
From the repository root:
```bash
npm install
npm run dev
```
The Vite dev server runs at `http://localhost:5173`.

To build for production:
```bash
npm run build
```

---

## 6. GIS & Map Configuration

- Vector tiles and road search endpoints are served by `backend/app/routes/gis_routes.py`.
- Pilot road datasets are included under `backend/app/gis/data/pilot/`.
- Frontend map components use Leaflet (`leaflet`, `leaflet.vectorgrid`, `react-leaflet`) in `src/components/admin/dashboard/DashboardMapWorkspace.jsx` and `srams-gis/`.

---

## 7. Android Application Setup

- Android source code is located in `srams-gis/android-app/` with shared GIS contracts in `srams-gis/kotlin/`.
- Open `srams-gis/android-app` in Android Studio, configure your local `API_BASE_URL` to point to your Flask backend (e.g., `http://10.0.2.2:5000` for Android Emulator), and sync Gradle.

---

## 8. AI / YOLO Integration Status

- No trained YOLO model weights (`.pt` / `.onnx`) or inference pipeline are stored in this repository.
- Any future AI/YOLO model weights must be distributed separately (e.g., via Git LFS or external artifact storage) and configured via environment variables.

---

## 9. Testing

### Backend
```bash
cd backend
python -m pytest -q
```
*(Note: `tests/test_osm_ingestion.py` and `tests/test_security_and_workflows.py` require `pyarrow`.)*

### Frontend
```bash
npm run build
```

---

## 10. Common Setup Issues

- **MySQL SSL errors with Aiven**: Ensure `DB_SSL_CA` in `backend/.env` points to your local `ca.pem` file.
- **CORS errors**: Verify `CORS_ALLOWED_ORIGINS` in `backend/.env` includes your frontend origin (`http://localhost:5173`).
- **Missing `pyarrow` in pytest**: Install `pyarrow` or ignore OSM ingestion tests when running locally.
