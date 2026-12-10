# SRAMS — Administration Dashboard GIS Integration Audit

## Executive Summary & Direct Answer

**What prevents the actual SRAMS GIS map and road geometries from appearing inside the Road Condition Map panel of `/admin/dashboard`?**
1. **Frontend Wiring Gap**: In `src/pages/admin/AdminDashboard.jsx`, `<DashboardMapWorkspace />` is rendered with **no `children`**. In `src/components/admin/dashboard/DashboardMapWorkspace.jsx` (lines 21–32), when `children` is omitted, it unconditionally renders the static placeholder `"No road segments available to display"`. No GIS component (`SramsGisWorkspace` or `GISMap`) is mounted inside it, and no GIS API calls are made from `/admin/dashboard`.
2. **Database Schema Gap**: Read-only inspection of the live MySQL database (`srams_db` on `mysql-22f1fd88-srams.b.aivencloud.com` in `backend/.env`) confirms **zero GIS tables exist** (only the 16 core tables: `admin_sessions`, `administrators`, `departments`, `engineers`, `inspections`, etc.). Even after wiring the frontend, live Pune road geometries and MVT tiles cannot load until GIS migrations and Pune road data are applied to the database.

**Smallest safe set of changes required:**
1. Pass `SramsGisWorkspace` (configured in compact/embedded mode: `showOverviewStrip={false}`, `enableCitizenReporting={false}`, `apiBaseUrl="/api/v1"`, `getAuthToken={getStoredAuthToken}`, `authPrincipal={user}`) as `children` to `<DashboardMapWorkspace>` in `src/pages/admin/AdminDashboard.jsx`, importing `../../../srams-gis/react/styles.css`.
2. Ensure the `.srams-map-canvas-slot` container in `src/styles/adminDashboard.css` gives the embedded Leaflet map an explicit height (preserving the 65:35 grid ratio).
3. Apply the GIS database migrations and Pune road dataset to MySQL (blocked pending explicit approval).

---

## 1. Existing Dashboard Map Architecture
- **`src/pages/admin/AdminDashboard.jsx` (lines 71–114)**: Renders `DashboardSidebar`, `DashboardHeader`, and the two-column workspace grid containing `<DashboardMapWorkspace />` (with no props or `children`) and `<RepairPriorityPanel />`.
- **`src/components/admin/dashboard/DashboardMapWorkspace.jsx` (lines 1–36)**: A pure layout wrapper with `#srams-road-map-canvas.srams-map-canvas-slot` (`data-testid="road-condition-map-container"`). It has no state, no API calls, and no Leaflet/GIS imports. When `children` is falsy, it renders `.srams-map-empty-state` (`"No road segments available to display"`).
- **`src/styles/adminDashboard.css`**: `.srams-primary-workspace-grid` uses `grid-template-columns: minmax(0, 65fr) minmax(0, 35fr);` to enforce the 65:35 map-to-priority-panel ratio.

## 2. Existing GIS Component Architecture
- **`srams-gis/react/SramsGisWorkspace.jsx` (821 lines)**: The full, self-contained GIS workspace component. Accepts `apiBaseUrl`, `getAuthToken`, `getCsrfToken`, `credentials`, `authPrincipal`, `assignedEngineers`, `initialCenter`, `initialZoom`, `initialRegionId`, `layers`, `enableCitizenReporting`, `showOverviewStrip`, `onSegmentSelect`, `focusSegmentRequest`, `onSummaryLoaded`, and `onMaintenanceLoaded`.
- **`srams-gis/react/GISMap.jsx` (179 lines)**: Wraps `react-leaflet` `MapContainer`, imports `leaflet/dist/leaflet.css`, mounts `GISBaseLayer` (OSM basemap), `ActiveCoverageLayer`, `VectorRoadLayer` (MVT via `leaflet.vectorgrid`), and `RoadSegmentLayer`, and includes a `ResizeObserver` (`map.invalidateSize({ pan: false })`) so it adapts to container resizes.
- **`src/services/gisService.js` (33 lines)**: Instantiates `createGisClient({ baseUrl: '/api/v1', getAuthToken: getStoredAuthToken, validateContracts: false })` from `srams-gis/core/gisClient.ts`.
- **`src/pages/gis/NationalGISPage.jsx` (141 lines)**: Reference integration of `SramsGisWorkspace` at `/gis`.

## 3. Exact Files & Components Needing Modification (When Approved)
1. `src/pages/admin/AdminDashboard.jsx`: Import `SramsGisWorkspace` and `srams-gis/react/styles.css`, and pass `<SramsGisWorkspace ... />` inside `<DashboardMapWorkspace>`.
2. `src/styles/adminDashboard.css`: Ensure `.srams-map-canvas-slot` has a defined min-height/height compatible with `SramsGisWorkspace` without breaking the 65:35 grid.

## 4. Existing API Endpoints & Response Structures
Configured in `src/services/gisService.js` (`baseUrl: '/api/v1'`, proxied by `vite.config.js` to `http://127.0.0.1:5000`):
- `GET /api/v1/gis/regions/active` — Active onboarded regions/municipalities.
- `GET /api/v1/gis/regions` — Administrative hierarchy (States, Districts, Municipalities).
- `GET /api/v1/gis/roads/bbox` — Road segments within bounding box.
- `GET /api/v1/gis/roads/search` — Road segment search.
- `GET /api/v1/gis/tiles/{z}/{x}/{y}.pbf` — MVT vector tiles for `VectorRoadLayer`.
- `GET /api/v1/gis/summary` & `GET /api/v1/gis/coverage` — Jurisdiction summary and coverage metrics.

## 5. Authentication & Jurisdiction Compatibility
- `AdminDashboard.jsx` uses `useAuth()` (`AuthContext`), which stores the same Bearer token retrieved by `getStoredAuthToken()` in `src/services/authService.js`.
- Passing `getAuthToken={getStoredAuthToken}` and `authPrincipal={user}` to `SramsGisWorkspace` (matching `NationalGISPage.jsx`) is directly compatible with the Administration Dashboard's authentication and department/jurisdiction context.

## 6. Database & Pune Road-Data Status (Read-Only Inspection)
- **Database**: `srams_db` on `mysql-22f1fd88-srams.b.aivencloud.com`.
- **Tables Present (16)**: `admin_sessions`, `administrators`, `assignment_activity_history`, `assignment_id_counters`, `department_id_counters`, `departments`, `engineer_sequence_counters`, `engineer_sessions`, `engineers`, `inspection_assignments`, `inspection_damage_types`, `inspection_id_counters`, `inspection_photographs`, `inspection_safety_hazards`, `inspections`, `notifications`.
- **GIS Tables**: **None present.** No Pune road geometry records exist in the live database.

## 7. Recommended Component Reuse Strategy
- **Reuse `SramsGisWorkspace` directly** inside `<DashboardMapWorkspace>` rather than building a new map or duplicating `GISMap` + `VectorRoadLayer` wiring.
- Configure it for embedded dashboard use: `showOverviewStrip={false}`, `enableCitizenReporting={false}`, `apiBaseUrl="/api/v1"`, `getAuthToken={getStoredAuthToken}`, `authPrincipal={user}`.

## 8. Risks & Dependencies
- **Hard Dependency**: Live MySQL GIS tables and Pune road records must be migrated/seeded before any road geometries or MVT tiles can render.
- **CSS Scoping**: `srams-gis/react/styles.css` must be scoped/checked inside `.srams-map-canvas-slot` so it does not overflow the 65:35 grid.

## 9. Step-by-Step Implementation Plan
1. Approve and run GIS database migrations + Pune road dataset import on MySQL.
2. Mount `<SramsGisWorkspace showOverviewStrip={false} enableCitizenReporting={false} ... />` inside `<DashboardMapWorkspace>` in `src/pages/admin/AdminDashboard.jsx`.
3. Adjust `.srams-map-canvas-slot` height in `src/styles/adminDashboard.css` if needed.
4. Verify `/admin/dashboard` in the browser: confirm OSM basemap, MVT `/api/v1/gis/tiles/...` 200 responses, Pune road geometries, and 65:35 layout.

## 10. Definition of Done
- `/admin/dashboard` renders the live `SramsGisWorkspace` inside the **Road Condition Map** panel (preserving the 65:35 layout), displaying real SRAMS Pune road geometries and condition overlays from MySQL via `/api/v1/gis/*` and MVT tiles.
