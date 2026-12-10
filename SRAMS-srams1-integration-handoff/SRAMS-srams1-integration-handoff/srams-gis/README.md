# `srams-gis` — Independent SRAMS Pan-India GIS Module

Reusable, cross-platform mapping product extracted from SRAMS while keeping the existing **Flask + MySQL** backend (`backend/`) as the single source of truth.

## Architecture Layers

1. **`contracts/` (`contracts/schema/srams-gis-contracts.schema.json`, `contracts/index.ts`)**
   - Shared TypeScript data contracts + runtime payload validators matching the Flask GIS, Department Admin, Civil Engineer, Inspection/Maintenance, and Citizen Reporting APIs (`1.0.0`).
   - 1:1 parity with Kotlin data contracts in `kotlin/src/main/kotlin/com/srams/gis/contracts/SramsGisContracts.kt`.
2. **`core/` (`core/index.ts`)**
   - Framework-agnostic pure JS/TS core (zero React or Leaflet DOM dependency):
     - Configurable `createGisClient({ baseUrl, getAuthToken, fetchFn })` including `searchRoadSegments`, `fetchRoadSegmentsByIds` (`POST /road-segments/batch` for corridors >40 segments), `submitCitizenReport`, `submitRoadInspection`, `updateRoadMaintenance`, and `buildVectorTileUrl({ condition, highway, priority, cacheBuster })`
     - Genuine `createAuthClient({ baseUrl, engineerBaseUrl, storage })` supporting Department Administrators and Municipal Civil Engineers with JTI token revocation on sign-out
     - External tile provider adapter + bounded runtime fallback state machine (`resolveTileProviderConfig`, `createTileRuntimeState`, `reduceTileRuntimeEvent`)
     - Shared constants, priority options, work-status labels, coverage separation helpers, zoom weights, and bbox helpers.
3. **`react/` (`react/index.js`, `react/styles.css`)**
   - Reusable `<SramsGisWorkspace />` component and standalone Leaflet/MVT subcomponents decoupled from the SRAMS website shell.
   - Configurable host props: `apiBaseUrl`, `getAuthToken`, `authPrincipal`, `tileEnv`, `tileConfig`, `initialCenter`, `initialZoom`, `minZoom`, `maxBounds`, `initialRegionId`, `layers`, `theme`, `enableCitizenReporting`.
4. **`kotlin/` (`com.srams.gis.*`) & `android-app/`**
   - Native Kotlin SDK (`SramsGisClient`, `SramsLocationBridge`, `SramsTileProviderManager`, `SramsGisPalette`, `SramsGisContracts.kt`) + `MapLibreSramsAdapter` for Android.
   - `android-app/` provides a native Android reference app (`MainActivity.kt`, `CitizenReportActivity.kt`) wiring MapLibre Android SDK, `FusedLocationProviderClient` GPS, camera capture, and citizen road reporting directly over `kotlin/`.
   - JVM unit tests execute with Gradle + JDK 17 (`npm run test:kotlin`). Native Android APK assembly / emulator UI testing requires Android SDK (`ANDROID_HOME`) + Android Studio.
5. **`demo/` (`demo/vite.config.js`) & `examples/host-consumer/`**
   - Standalone Vite web demo running independently on `http://127.0.0.1:5174` proxying `/api` to the Flask backend on `http://127.0.0.1:5000`.
   - `examples/host-consumer/` verifies consuming compiled `dist-lib/` artifacts in an external React host without main SRAMS website imports.

## Host Application Integration Example (React)

```jsx
import 'srams-gis/react/styles.css';
import { SramsGisWorkspace } from 'srams-gis/react';

export function HostCityMap({ token }) {
  return (
    <SramsGisWorkspace
      apiBaseUrl="/api/v1"
      getAuthToken={() => token}
      initialCenter={[18.5204, 73.8567]}
      initialZoom={11}
      enableCitizenReporting={true}
      theme={{ primaryColor: '#163657', accentColor: '#0f766e' }}
    />
  );
}
```

## Independent Commands (`cd srams-gis`)

- **Run contract, core, and React module tests:** `npm test`
- **Run Kotlin JVM SDK compile & unit tests:** `npm run test:kotlin`
- **Build standalone demo app (`dist-demo/`):** `npm run build`
- **Build embeddable library bundle (`dist-lib/`):** `npm run build:lib`
- **Run standalone demo dev server (`127.0.0.1:5174`):** `npm run dev`
- **Verify external third-party React host bundle:** `npx vite build --config examples/host-consumer/vite.config.js && node examples/host-consumer/verify-host.mjs`

## Authentication & Privacy Scope Transparency

- **Department Administration (`implemented`)**: Verified via `/api/departments/login`, `/me`, `/logout` (JTI revocation in `revoked_auth_tokens`), Civil Engineer provisioning/deactivation (`/api/departments/engineers`), and maintenance work-order assignment/scheduling (`PATCH /api/v1/road-segments/<id>/maintenance`).
- **Civil Engineer (`implemented`)**: Verified via `/api/engineers/login`, `/me`, `/logout` (JTI revocation), field road inspection verification (`POST /api/v1/road-segments/<id>/inspections`) with optional field evidence photo privacy redaction, and jurisdiction maintenance queue (`GET /api/v1/gis/maintenance`).
- **Citizen (`public_map_and_anonymous_reporting`)**: Public pan-India map browsing, location-aware search, road inspection reading, and geotagged reporting (`POST /api/v1/reports` with `issue_type`, timestamp, bearing, and optional photo) without citizen accounts. Uploaded citizen and inspection photos undergo EXIF orientation transpose, OpenCV Haar face/profile detection, Haar + morphological license-plate detection with Gaussian blur/pixelation, full EXIF metadata stripping into `redacted_previews/`, and fail-closed raw original isolation under `raw_originals/`.
