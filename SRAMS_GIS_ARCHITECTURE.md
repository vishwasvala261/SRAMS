# SRAMS GIS Architecture

## 1. Backend GIS Layer (`backend/app/gis/`)
- **MVT Vector Tiles:** `mvt_service.py` serves Mapbox Vector Tiles (SRID 4326) with zoom-dependent highway filtering and bounded caching.
- **Spatial Queries & Search:** `search_service.py`, `boundaries.py`, `regions.py`, `national_overview.py`.
- **Road Segmentation & Assessment:** `segmentation.py`, `assessment_service.py`, `privacy_service.py`.
- **Routes:** `backend/app/routes/gis_routes.py` registered on `create_app()`.

## 2. Shared GIS SDK (`srams-gis/`)
- **Core:** `srams-gis/core/gisClient.ts`, `tileProvider.ts`, `authClient.ts`, `constants.ts`.
- **React Components:** `srams-gis/react/GISMap.jsx`, `VectorRoadLayer.jsx`, `SramsGisWorkspace.jsx`, `RegionSelector.jsx`, `MapSearch.jsx`, `RoadFilters.jsx`.
- **Contracts:** `srams-gis/contracts/schema/srams-gis-contracts.schema.json`.

## 3. Authentication
- Web portal routes continue using HTTP-only session cookies + CSRF.
- GIS/mobile routes use Bearer-token validation via `backend/app/services/auth_service.py`.

## 4. Future Integration Readiness (Deferred)
- Android (`srams-gis/android-app/`, `srams-gis/kotlin/`) and YOLOv8 road damage detection are deferred to Phases 3 and 4.
