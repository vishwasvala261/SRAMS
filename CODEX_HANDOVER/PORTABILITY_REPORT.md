# Portability Report

**Date:** 2026-12-11

## Changes prepared in the release copy

- Replaced machine-specific GIS, privacy, model, backup, and temporary paths with project-relative or user-configurable paths.
- Added root and backend `.env.example` templates with blank secrets, no local database fallback, disabled AI by default, and automatic schema bootstrap disabled.
- Added Windows environment configuration, setup, start, stop, and installation verification scripts.
- Added portable MySQL tablespace configuration that requires an explicit absolute external data directory rather than assuming a particular drive.
- Updated Kotlin verification to discover Java/Gradle and avoid malformed command-line arguments when Java is installed under a path containing spaces.
- Added setup, license/provenance, and model-supply documentation.

## Verification status

- PowerShell parser: all 6 release `.ps1` files parse without errors.
- JavaScript tests: 31 passed, 0 failed.
- Frontend production build: passed (184 modules); existing CSS parser and large-chunk warnings remain.
- Python backend suite: run is in progress or its final result is recorded in the publication report.
- Kotlin/JVM verification was started against the locally available JDK 17 and Gradle installation; final result is recorded in the publication report.
- Android APK remains unavailable on this host because Android SDK is not configured.

## Runtime limits

This report does not claim a live Aiven connection, database migration, OSM import, corridor backfill, or Android APK build. Aiven credentials and certificates are intentionally absent. AI damage detection remains unavailable until an authorized model is supplied by the operator.

