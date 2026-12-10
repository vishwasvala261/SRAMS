# SRAMS Native Android GIS Reference Application

This folder (`srams-gis/android-app`) provides the native Android reference application built directly over the cross-platform Kotlin SDK (`srams-gis/kotlin`). It contains **zero duplicated contracts or WebView wrappers**:

- **Shared SDK source**: `app/build.gradle.kts` compiles `../../kotlin/src/main/kotlin` (`SramsGisContracts.kt`, `SramsGisClient.kt`, `MapLibreSramsAdapter.kt`, `SramsLocationBridge.kt`, `SramsTileProviderManager.kt`).
- **Native MapLibre GL rendering**: `MainActivity.kt` loads MapTiler or bounded OSM fallback tiles cleanly separated from the `srams-mvt` road/boundary vector source.
- **Native GPS & Camera Evidence Upload**: `CitizenReportActivity.kt` requests runtime `ACCESS_FINE_LOCATION` / `ACCESS_COARSE_LOCATION` permissions via `FusedLocationProviderClient`, supports camera & gallery image capture, validates 10 MB upload limits, and submits multipart geotagged citizen reports directly to the authoritative Flask + MySQL `/api/v1/reports` endpoint.

## Reproducible Android Studio / APK Build Procedure

> **Environment Status**: On the current development Windows workstation, JDK 17 + Gradle 9.2.0 compile and pass all pure-JVM unit tests in `srams-gis/kotlin`, while **Android SDK (`ANDROID_HOME`), `adb`, `emulator`, and `sdkmanager` are not installed**. APK compilation requires an installed Android SDK 35 toolchain.

1. Install **Android Studio** (or Android Command-Line Tools) with **Android SDK Platform 35**, **Build-Tools 35.0.0**, and **Android Emulator**.
2. Set `ANDROID_HOME` (or create `srams-gis/android-app/local.properties` containing `sdk.dir=<path-to-android-sdk>`).
3. Configure `SRAMS_API_BASE_URL` in `app/build.gradle.kts` (`http://10.0.2.2:5000` for Android Emulator, or your Flask LAN IP for physical devices) and optionally set `SRAMS_MAPTILER_API_KEY`.
4. Open `srams-gis/android-app` in Android Studio and click **Build APK(s)** / **Run**, or run via CLI with Android SDK installed:
   ```powershell
   gradle :app:assembleDebug
   ```
5. Verify against the live Flask + MySQL server running on port `5000`.
