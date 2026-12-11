# SRAMS Android Integration Handover

**Status:** Citizen Android integration handover baseline  
**Android project:** `srams-app/`  
**Application/package ID:** `com.srams.app`  
**Base branch:** `srams-app`  
**Base tag:** `engineer-complete`  
**Base commit:** `39521726a6c5fd2af6aeda8dedf4c163aca476e8`  
**Handover branch:** `android-integration-handover-verified`

---

## 1. Authoritative source and branch selection

Use the existing Android project at the repository root:

```
srams-app/
```

The verified Android application package is `com.srams.app`.

Citizen implementation source:

```
srams-app/app/src/main/java/com/srams/app/citizen/
```

Top-level application navigation:

```
srams-app/app/src/main/java/com/srams/app/navigation/AppNavHost.kt
```

Citizen navigation graph:

```
srams-app/app/src/main/java/com/srams/app/citizen/navigation/NavGraph.kt
```

### Required base

The `engineer-complete` tag resolves to commit:

`39521726a6c5fd2af6aeda8dedf4c163aca476e8`

The `srams-app` branch points to that same commit (comparison: identical, zero commits ahead/behind). Therefore, **`srams-app` is the correct base branch** for the Android integration work.

### Incorrect branch / archived folder clarification

The branch `citizen-android-integration` does **not** contain `srams-app/app/src/main/java/com/srams/app/navigation/AppNavHost.kt`; that path returns not found on that branch. Do not use `citizen-android-integration` as the Android project base.

The folder `citizen-android/` is archived under the tag `archive/citizen-android`. It is not the integration target. Do not restore, copy from, or build the integration around that archived folder.

Do not base this work on `main` or `new-main`.

---

## 2. Scope boundary: Citizen Android only

The task covered by this handover is the **Citizen Android application integration**.

The Engineer side is already live and verified. It is explicitly **out of scope** for this handover.

**Do not change, refactor, replace, rewire, or otherwise modify the Engineer application flow.** This includes its navigation graph, screens, ViewModels, API clients, authentication, inspection workflow, and existing backend routes. Do not change the Administration or Engineer web portals as part of Citizen integration.

`AppNavHost.kt` currently wires both `citizenNavGraph` and `engineerNavGraph`. Preserve the Engineer graph and its behavior while integrating Citizen features.

---

## 3. Existing Android application

Verified Android configuration from `srams-app/app/build.gradle.kts`:

- Namespace: `com.srams.app`
- Application ID: `com.srams.app`
- Kotlin + Jetpack Compose
- Android Navigation Compose
- MVVM-oriented screen/ViewModel structure
- Retrofit and OkHttp dependencies
- Kotlin serialization
- Preferences DataStore
- Coil Compose
- Play Services Location
- Java 17
- Compile SDK 35
- Minimum SDK 26
- Target SDK 35

The app module reads these local properties:

| Property | Default in project | Integration note |
|---|---|---|
| `API_BASE_URL` | `http://10.0.2.2:5000/` | Emulator-to-host Flask URL; set an environment-appropriate URL for other devices/environments. |
| `USE_MOCK_API` | `true` | Mock mode is enabled by default. Switch only after the real Citizen API contract is verified and connected. |

The default values are read from `srams-app/local.properties` (when present). Do not commit local secrets or machine-specific configuration.

### Citizen navigation currently present

The Citizen navigation graph defines these routes:

- `welcome`
- `login`
- `register`
- `home`
- `department`
- `report/photos`
- `report/details`
- `report/location`
- `report/review`
- `report/success`
- `complaints`
- `complaint/{id}`
- `profile`

The existing Citizen screens and navigation are the integration starting point. Preserve the current UI and flow where practical; connect them to verified backend contracts rather than rebuilding the application.

The checked-in Citizen graph currently references sample data in the report-success flow. Treat sample/mock content as UI scaffolding, not proof of a live backend integration.

---

## 4. Backend route verification: important limitation

The backend files were checked at the authoritative base commit `39521726a6c5fd2af6aeda8dedf4c163aca476e8`.

The Flask application factory registers these route modules:

- `location_routes`
- `department_routes`
- `auth_routes`
- `engineer_routes`
- `engineer_auth_routes`
- `inspection_routes`
- `assignment_routes`
- `web_routes`

**No Citizen-specific authentication, profile, complaint, attachment, complaint-history, comment, or citizen-notification routes were found in the registered route modules at this base commit.**

Consequently, the Citizen endpoint list from earlier draft handovers must not be treated as implemented or verified against this branch. In particular, do not assume that routes such as `/api/citizen/auth/register`, `/api/citizen/complaints`, or `/api/citizen/notifications` exist here.

For every Citizen API endpoint, request field, response field, multipart field, status value, or query parameter not confirmed in the current backend route implementation, label it **TO VERIFY**. Do not invent endpoint paths or payload schemas. The backend owner must first confirm whether the route exists on the deployed backend, add it if it is part of the agreed scope, and document its exact contract.

### Routes verified in backend source (reference only)

The following are the authentication routes explicitly present in the checked-in route files:

| Method | Route | Verified purpose |
|---|---|---|
| POST | `/api/auth/login` | Administration login |
| GET | `/api/auth/me` | Current Administration session |
| POST | `/api/auth/logout` | Administration logout |
| POST | `/api/engineer/auth/login` | Engineer login |
| GET | `/api/engineer/auth/me` | Current Engineer session |
| POST | `/api/engineer/auth/logout` | Engineer logout |
| GET | `/api/engineer/details` | Authenticated Engineer details |

These are not Citizen endpoints. They are documented only to make the current backend boundary clear. **Do not use Administration or Engineer credentials/endpoints as a substitute for Citizen authentication.** Do not modify these flows during Citizen integration.

Other verified route families in the backend include Engineer inspections and assignments, Administration inspections and assignments, Administration/Engineer notifications, department registration, and location-directory lookups. These are outside the Citizen integration scope unless a specific read-only dependency is separately approved. Engineer-side functionality must remain unchanged.

### Citizen API contract checklist — all currently TO VERIFY

Before connecting a Citizen screen to a live endpoint, verify the route and its request/response contract in the actual deployed backend and its `backend/app/routes/` source:

- [TO VERIFY] Citizen registration endpoint and request fields.
- [TO VERIFY] Citizen login endpoint and request fields.
- [TO VERIFY] Citizen current-session/profile endpoint.
- [TO VERIFY] Citizen logout endpoint.
- [TO VERIFY] Citizen profile read/update/password endpoints and fields.
- [TO VERIFY] Citizen complaint-create endpoint, JSON/multipart mode, and exact field names.
- [TO VERIFY] Photo upload endpoint, multipart field name(s), limits, and response.
- [TO VERIFY] GPS coordinate field names and coordinate order.
- [TO VERIFY] Road/segment matching endpoint, response keys, and matching status values.
- [TO VERIFY] Citizen complaint-list and complaint-detail endpoints.
- [TO VERIFY] Complaint status/history endpoint and status vocabulary.
- [TO VERIFY] Complaint comments endpoints and payload fields.
- [TO VERIFY] Citizen notification endpoints and read-state operations.
- [TO VERIFY] Ownership and authorization behavior for every Citizen resource.

Until verified, keep these integrations behind the existing repository's mock/placeholder boundary. Do not silently ship a screen that appears connected while still using sample data.

---

## 5. Authentication and security: verified facts

The backend uses **Flask cookie-based server sessions**, not Bearer-token authentication.

The exact configured Flask cookie name in the checked-in `backend/app/config.py` default is:

`srams_admin_session`

The cookie stores Flask's signed session. The server-side session manager uses separate keys within that session:

- `sid` — Administration session key.
- `esid` — Engineer session key.

These are session keys, **not separate browser cookie names**. No Citizen-specific session key or Citizen login route was verified in the inspected backend files at the handover base.

The CSRF request header constant in `backend/app/utils/session_manager.py` is:

`X-CSRF-Token`

The verified Administration and Engineer login/current-session responses include a `csrf_token` value. Protected state-changing requests validate the CSRF token and, when an Origin header is supplied, validate that Origin against the configured allowed origins.

### Citizen integration implications

- Do not implement Bearer-token authentication on the assumption that the current backend issues Citizen bearer tokens.
- Do not assume the Administration `sid` or Engineer `esid` is a Citizen session.
- Do not reuse Engineer or Administration authentication for Citizens.
- Do not disable CSRF, Origin checks, session validation, or ownership checks to make the Android app connect.
- Do not hardcode session cookies or CSRF tokens.
- **TO VERIFY:** the authentication mechanism, cookie/session scope, CSRF bootstrap, and Origin behavior for the actual Citizen API before implementing Citizen login/session persistence.
- Once a Citizen session contract is implemented and verified, use a secure OkHttp cookie-persistence approach appropriate to that exact contract.

The Flask cookie's default name is verified from the checked-in configuration. A deployed environment may have additional configuration or proxy behavior; verify the actual Set-Cookie response in the target environment before diagnosing connectivity.

---

## 6. GIS and Pune road data

The SRAMS project has an existing Pune PMC GIS dataset in the shared server-side database environment. Previously verified import figures were:

- 132,307 road segments
- 132,307 road-segment source records
- 53,574 road corridors

These figures describe the previously verified Pune GIS import; confirm the current target database/environment before relying on them as a live deployment check.

The Android application must not connect directly to MySQL and must not bundle or duplicate the Pune GIS database. GIS and road matching should be performed by the backend and exposed through approved APIs.

The intended Citizen reporting flow is:

1. Citizen grants location permission.
2. Android obtains the device location.
3. Citizen adds report details and photographs.
4. Android submits the report data to the approved backend contract.
5. Backend validates and processes the report.
6. Backend performs road/segment matching when the relevant service and route are available.
7. Android displays the backend's response.

**TO VERIFY:** the exact Citizen reporting endpoint, coordinate field names/order, road-matching endpoint, road/segment response fields, duplicate-detection response, image-processing response, and status vocabulary. These names must be taken from the actual backend route and service implementation; do not infer them from UI labels or database model names.

Do not ship a second local copy of the Pune dataset in the Android app. The database remains server-side. A separate database export is needed only if a developer is explicitly setting up an independent backend environment, not for ordinary Android API integration.

---

## 7. Citizen integration work plan

Work only in the Citizen package and the minimum shared Android infrastructure required to connect it. Do not change Engineer-side files or behavior.

### Stage 1 — Establish the real API contract

- Inspect the deployed backend and the current `backend/app/routes/` source.
- Confirm which Citizen routes actually exist.
- Record exact methods, paths, request fields, response fields, multipart names, status codes, authentication, and error formats.
- Mark any unimplemented or uncertain item **TO VERIFY**.
- Do not invent endpoints to match existing UI screens.

### Stage 2 — Configure connectivity

- Configure `API_BASE_URL` using local properties/build configuration.
- Keep secrets and local configuration out of Git.
- Confirm the target backend is reachable from the chosen emulator/device.
- Keep `USE_MOCK_API=true` until the matching real API contract is verified; then switch the Citizen integration to real API mode in the appropriate development configuration.

### Stage 3 — Citizen authentication

- Implement only the Citizen authentication mechanism actually supported by the backend.
- If the verified Citizen backend uses cookie sessions, persist cookies securely and follow its CSRF contract.
- If Citizen authentication does not yet exist, report the dependency; do not borrow Engineer/Admin login.

### Stage 4 — Citizen dashboard and profile

- Replace sample Citizen data only when corresponding real endpoints are verified.
- Verify profile fields and dashboard summary fields before binding them to UI models.
- Handle loading, empty, unauthorized, and server-error states.

### Stage 5 — Citizen report submission

- Connect details, photo, and location screens to the verified request contract.
- Confirm exact GPS coordinate names and order.
- Confirm exact multipart field names, image constraints, and upload response.
- Keep image and location permissions explicit and handle denial gracefully.
- Display the backend's actual report result; do not fabricate a road match or report ID.

### Stage 6 — Complaint list and detail

- Connect list/detail/history/comments only when the corresponding endpoints are verified.
- Display only server-returned status values.
- Enforce server-side ownership; do not rely on client-side filtering as an authorization control.

### Stage 7 — Notifications

- Integrate only after Citizen notification routes and read operations are verified.
- Do not repurpose Administration or Engineer notification routes.

### Stage 8 — Test and report

- Test against the actual target backend, not only mock data.
- Test successful and failed authentication, expired sessions, denied permissions, upload failures, unmatched GPS locations, empty lists, and unauthorized resource access.
- Confirm no Engineer behavior changed.
- Record the exact build/test commands and results. Do not claim tests passed unless executed.

---

## 8. Backend, database, and deployment rules

- Android communicates with Flask APIs only.
- Android must never connect directly to Aiven/MySQL.
- Do not put database credentials, Flask secrets, API keys, or private environment variables in Android source or Git.
- Do not commit `.env` or local secrets.
- Preserve existing database tables and records.
- No dropping or truncating tables.
- Do not create duplicate database architecture for the mobile client.
- Reuse existing backend services and models where appropriate.
- Do not change unrelated Administration or Engineer modules.
- Any required backend schema/API changes must be additive, reviewed, and documented.
- Use HTTPS for deployed environments.
- Emulator default `http://10.0.2.2:5000/` is only a local development default; a physical device or remote developer needs a reachable host URL and appropriate network/firewall configuration.

---

## 9. Engineer-side protection boundary

The Engineer side is already live and verified. It is not part of the Citizen integration task.

Do not modify:

- `srams-app/app/src/main/java/com/srams/app/engineer/`
- `engineerNavGraph` wiring in `AppNavHost.kt`
- Engineer login/session handling
- Engineer API clients and models
- Engineer dashboard, inspection list, detail, and form workflows
- Engineer photo upload and inspection submission behavior
- Engineer backend routes, services, or database behavior

If a Citizen integration change appears to require changing an Engineer component, stop and report the dependency for review. Do not make the change unilaterally.

---

## 10. Definition of done

Citizen Android integration is complete only when all applicable items below have been tested against the real backend:

- [ ] Correct source branch and project path used.
- [ ] Application builds successfully.
- [ ] Citizen API contract is documented from backend source.
- [ ] No unverified endpoint or field is presented as implemented.
- [ ] Citizen registration/login works, if supported by the backend.
- [ ] Session persistence and logout work, if supported by the backend.
- [ ] Citizen dashboard/profile show real data where APIs exist.
- [ ] Report submission works with real location and photographs, if the endpoint exists.
- [ ] Road matching displays actual backend results, if exposed.
- [ ] Complaint list/detail/history/comments work where supported.
- [ ] Notifications work where supported.
- [ ] Error, loading, permission, and empty states are handled.
- [ ] No MySQL connection or database credential exists in the Android app.
- [ ] No Engineer-side source or behavior was changed.
- [ ] No security control was disabled.
- [ ] Changes are committed to a feature branch, not `main` or `new-main`.
- [ ] Final report lists tested flows, unimplemented APIs, remaining `TO VERIFY` items, and commit SHA.

## 11. Final handover note

The correct Android integration base is **`origin/srams-app` at `engineer-complete` / commit `39521726a6c5fd2af6aeda8dedf4c163aca476e8`**.

Use `srams-app/` and the `com.srams.app` package. The `citizen-android/` folder is archived and is not the integration target. The `citizen-android-integration` branch does not contain the verified `srams-app/` project path.

The Engineer side is live, verified, and out of scope. Protect it from all Citizen integration changes.

The checked-in backend at this base verifies cookie-based Flask sessions, the default cookie name `srams_admin_session`, session keys `sid` (Admin) and `esid` (Engineer), and the CSRF header `X-CSRF-Token`. It does **not** verify a Citizen-specific auth/session API or the previously claimed `/api/citizen/*` routes. Citizen API paths and payload fields must be marked **TO VERIFY** until confirmed in the actual backend route source/deployed environment.
