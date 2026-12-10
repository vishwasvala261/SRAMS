# AGENTS.md: SRAMS Engineer Android App

You are building the Civil Engineer Android App for SRAMS (Smart Road Asset Management System).

## 0. Ground rules
- Before every session, read `docs/WEBSITE_PARITY_RULES.md`. It must be followed for all UI text.
- Work only inside `engineer-android/`. Do not edit `citizen-android/`, `backend/`, `src/`, `public/`, or any website file.
- The website (`src/`) is the source of truth for engineer pages, field names, option lists, validation messages, and statuses. Do not invent fields, options, or status values.
- Keep every file under about 200 lines.
- Keep the project compiling after every group.
- Never commit `local.properties`, `build/`, keys, or secrets.

## 1. Project context
- Package: `com.srams.engineer`
- `minSdk = 26`, `targetSdk = 35`, `compileSdk = 35`
- Shared backend: Flask + MySQL (`backend/`), read-only from this project.
- During initial UI stages, use sample data in `data/mock/` only. Do not make network calls until backend integration is approved.

## 2. Tech stack (fixed)
- Kotlin, Jetpack Compose, Material 3, MVVM (`ViewModel` + `StateFlow`), Navigation Compose
- Retrofit + OkHttp + `kotlinx.serialization` (JSON)
- Coil for images

## 3. Design direction
- Calm, modern, civic palette: Primary Civic Teal `#0E5A5E`, Accent Amber `#F2A900`, Background `#F6F7F4`, Text `#1A1F1E`.
- Touch targets at least 48 dp. Colour is never the only status indicator.
- Loading, empty, success, and error states on every data screen.
- Plain-language errors; no technical codes shown to users.

## 4. Architecture
```
app/src/main/java/com/srams/engineer/
  ui/theme/         colours, typography, shapes, theme
  ui/components/    reusable cards, status pills, loading/empty/error states
  ui/screens/       login, dashboard, inspections, form, detail, notifications, profile, placeholder
  navigation/       routes and NavHost
  data/mock/        sample data only (until backend integration)
```
Screens call ViewModels only. ViewModels expose `StateFlow` UI state.
