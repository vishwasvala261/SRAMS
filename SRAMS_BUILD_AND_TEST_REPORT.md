# SRAMS — Build, Test & Environmental Verification Report

**Verification Policy:** Strictly read-only execution. No dependencies installed (`node_modules/` and `.venv/` absent in ZIP), no source files modified, no migrations executed, and no database state altered.

---

## 1. Host Environment Inventory

| Component | Detected State / Version | Notes / Environmental Blocker |
|---|---|---|
| **Node.js & npm** | `node v24.19.0`, `npm 11.17.0` | Installed natively on host; `node_modules/` absent in repository root & `srams-gis/` |
| **Python / pytest** | **Blocked / Absent in repo** | `.venv/` and `venv/` absent; `Get-Command python,python3,py,pytest` in sandbox raised `UnauthorizedAccessException` (`Access is denied`) on profile AppData shim |
| **MySQL 8.0 Server** | Client `8.0.46` present; Server **Stopped** | `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe` present; port `127.0.0.1:3306` closed; `.env` absent |
| **Java JDK** | OpenJDK `17.0.20.1` (`2026-08-18 LTS`) | Functional on host |
| **Gradle & Kotlin** | Cached Gradle `9.2.0` (`USERPROFILE\.gradle`), **No Repo Wrapper** | `gradlew` / `gradlew.bat` absent in both `srams-gis/android-app` and `srams-gis/kotlin`; Gradle execution in sandbox failed loading `native-platform.dll` |
| **Android SDK** | **Not Configured** | `ANDROID_HOME` & `ANDROID_SDK_ROOT` unset; `AppData\Local\Android\Sdk` inaccessible/absent inside sandbox |
| **Git Metadata** | **Absent** | `.git` directory not included (`Test-Path .git` -> `False`) |

---

## 2. Executed Commands & Observed Results

### 2.1 JavaScript / Contract / GIS Unit Suites (Node `--test`)

Executed in `<EDI_1>\SRAMS-main-final\SRAMS-main`:

| Command | Result | Passed / Failed | Scope & Caveats |
|---|---|---|---|
| `node --test srams-gis\tests\contracts.test.mjs` | **PASS** (Exit 0, `155.67ms`) | `3 / 3` passed | Validates TS contracts vs JSON Schema vs Kotlin contracts (`SramsGisContracts.kt`) and validators using static parsing |
| `node --test srams-gis\tests\core.test.mjs` | **PASS** (Exit 0, `200.22ms`) | `8 / 8` passed | Mocked `fetch` tests of `GisClient`, `AuthClient`, `tileProvider`, feature styling |
| `node --test srams-gis\tests\react.test.mjs` | **PASS** (Exit 0, `101.87ms`) | `2 / 2` passed | Static module isolation & barrel export check (does not compile JSX or mount DOM) |
| `node --test tests\roadSearch.test.mjs` | **PASS** (Exit 0, `158.49ms`) | `5 / 5` passed | Mocked `fetch` unit checks for `roadSearchUtils.js` & `gisService` helpers |
| `node --test src\__tests__\gisFrontend.test.mjs` | **PASS** (Exit 0, `180.19ms`) | `11 / 11` passed | Mocked `fetch` checks of GIS constants, tile URL builder, fallback adapter & `RoleSection` markup |

**Total Node Checks Executed:** **29 / 29 passing** (all unit/contract/static checks using mocked HTTP transports; zero DOM component tests or live backend assertions).

### 2.2 Frontend Production Build (`Vite`)

* **Command:** `npm run build` (`vite build`)
* **Result:** **FAIL (Exit 1)**
* **Output:** `'vite' is not recognized as an internal or external command, operable program or batch file.`
* **Reason:** `node_modules/` was excluded from the project archive and `npm install` was intentionally not run during this read-only audit.

### 2.3 Kotlin SDK & Android App Build Check

* **Command:** `powershell -NoProfile -ExecutionPolicy Bypass -File srams-gis\scripts\verify-kotlin.ps1`
* **Result:** **FAIL (Exit 1)**
* **Observed Output:**
  * `JAVA_HOME: %JAVA_HOME%`
  * `Kotlin Compiler (kotlinc): bundled via Gradle Kotlin plugin`
  * `Gradle: <USER_PROFILE>\.gradle\wrapper\dists\gradle-9.2.0-bin\11i5gvueggl8a5cioxuftxrik\gradle-9.2.0\bin\gradle.bat`
  * `Android SDK: NOT_CONFIGURED (JVM SDK unit tests only)`
  * Error: `Gradle could not start your build. > Could not initialize native services. > Failed to load native library 'native-platform.dll' for Windows 11 amd64.`
* **Android Studio / APK Status:** Cannot verify `assembleDebug` or produce an APK because neither `gradlew.bat` nor Android SDK (`compileSdk = 35`) is configured in the project/environment.

### 2.4 Backend Python Test Suite (Static Inventory & Failure Analysis)

* **Test Suite Size:** **19 files**, **123 `def test_` test functions** across `backend/tests/test_*.py` (`pytest.ini` configures `pythonpath = .`).
* **Runtime Execution Blocker:** No `.venv/`/`venv/` in workspace; host Python binaries outside workspace are blocked (`Access is denied`) in sandbox, preventing `pytest` collection/execution during read-only audit.
* **Verified Code-Level Failures Upon Running `pytest`:** Direct code inspection proved that even once Python dependencies (`backend/requirements.txt`) are installed, multiple backend tests **will fail** due to post-handoff merge regressions:
  1. `test_config_env.py`: `test_config_points_to_external_env_and_loads_with_override_false` asserts `cfg_mod.EXTERNAL_ENV_PATH == Path(r"<EDI_1>\env\.env")` and `override=False`, but `backend/app/config.py:18` uses `_ENV_PATH` with `override=True` and has no `EXTERNAL_ENV_PATH`.
  2. `test_gis_api.py`: `_seed_gis` only patches `config.gis_privacy_storage_dir`, leaving `gis_tile_cache_seconds`, `max_image_upload_bytes`, `gis_gps_max_accuracy_m`, `gis_gps_match_max_distance_m`, and `gis_duplicate_radius_m` undefined on `Config`, causing `AttributeError` in `get_vector_tile` (`line 1590`) and `create_citizen_report` (`lines 1654,1668,1669,1679,1703`).
  3. `test_security_and_workflows.py`: Calls `POST /api/departments/login`, `POST /api/departments/engineers`, `POST /api/engineers/login` (all return `404 Not Found` in `SRAMS-main`), sends Bearer headers that crash with `KeyError: 'auth'` in `gis_routes.py:1947`, and calls `/api/v1/road-segments/<id>/inspections` which crashes on missing `Config.max_image_upload_bytes`.
  4. `test_department_auth.py` (or any call to `GET /api/departments?governing_body_id=...`): Hits `KeyError: 'db'` at `department_routes.py:85`.

---

## 3. Summary of Environmental & Code Blockers

1. **Missing Runtime Tooling in Folder:** `node_modules/` and Python `.venv/` must be cleanly provisioned from `package.json`, `srams-gis/package.json`, and `backend/requirements.txt` before builds/tests run.
2. **Database Service Stopped & Unconfigured:** MySQL 8.0 daemon must be started, `srams_db` created, and `backend/.env` configured with database credentials and `SECRET_KEY`.
3. **Android Toolchain Missing:** Android SDK Platform 35, build-tools, and Gradle wrapper (`gradlew` / `gradlew.bat`) are absent locally; `srams-gis/android-app` cannot build an APK in the current workstation configuration.
4. **Backend Code Regressions:** Fixing `Config`, `app/__init__.py`, `department_routes.py`, `gis_routes.py`, and migrations `012` & `015` is mandatory before backend integration tests or live app demos can pass.
