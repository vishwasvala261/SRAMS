# SRAMS GitHub Repository Audit

Audit date: 2026-12-11  
Active source: SRAMS-main/  
Requested destination: https://github.com/vishwasvala261/SRAMS  
Status: Audit recorded; publication not ready

## Repository and branch state

- The active project directory has no .git directory. Local branch, remote, tracked-file, untracked-file, and ignored-file counts are unavailable.
- The destination repository is public. Its existing main points to e6c157c56bfb52c98c675aa23e036b5401483184 (Complete repository handover: update README, env template, GIS corridors, and tests).
- Remote branches observed: citizen-android, main, pmc-map-data, srams1-integration-handoff, and srams-app.
- GitHub's comparison between srams1-integration-handoff (5b2adc6e79d5127baf6bccec9b6536ddb1e05257) and main reports diverged histories: main is four commits ahead and one behind, with merge base 5b99b2ec186447a8cf6813fdfff3c5c727d9d4fb.
- The remote contains the SRAMS application and existing documentation. The local project has no Git ancestry with which to prove its exact relationship to remote main.
- The user requested a separate branch called “new main.” Git branch names cannot contain spaces; the intended valid spelling is new-main. It has not been created or pushed.

No branch, commit, tag, or remote file was changed during this audit.

## Inventory summary

Current recursive file inventory:

| Scope | Files | Bytes |
| --- | ---: | ---: |
| Entire active tree, including generated/dependency content | 4,451 | 121,336,761 |
| Excluding node_modules, dist, build/Gradle output, Python caches, local storage and Testing storage | 760 | 37,154,584 |
| Files larger than 20 MB | 1 | — |

The filtered count still includes the nested SRAMS-srams1-integration-handoff copy and its ZIP; both are duplicate handover artifacts and should not be placed inside the published project tree.

### Project structure

- backend/ — Flask API, SQLAlchemy models, GIS/OSM and AI services, migrations, tests, and backend environment template.
- src/, public/, tests/ — React/Vite application, static assets, frontend tests.
- srams-gis/ — shared GIS TypeScript/React/Kotlin code and Android source.
- scripts/ — existing scripts; the requested portable setup/start/verification scripts are not all present.
- CODEX_HANDOVER/ — implementation, validation, and deployment reports.
- backend/app/gis/data/ — GIS source data, including Pune pilot assets and the LGD index.
- backend/ai_models/ — YOLO model, metadata, and showcase image.
- node_modules/, dist/, Kotlin/Gradle outputs and test caches — reproducible generated content; exclude and regenerate from manifests.
- Testing storage/ and backend/storage/inspections/ — local evidence/test images; exclude from publication unless each image is separately approved for redistribution.
- SRAMS-srams1-integration-handoff/ and its ZIP — nested duplicate project; exclude from the published root and retain untouched in the active workspace.

### Required or important files verified

- All migrations 001 through 017 are present locally.
- The required Phase 3A, 3B, 3C, E2E, browser verification, and road pipeline handover reports are present.
- package.json and package-lock.json are present.
- backend/requirements.txt is present; no Python lockfile is present.
- backend/ai_models/rdd2022_yolov8s.pt is 22,521,194 bytes, below GitHub's individual 100 MB file limit. Its inclusion remains subject to the license decision in the security report.
- Android Kotlin/Gradle source exists, but no Gradle wrapper was found. The Android app has not been built on this workstation; no Android SDK is configured.

## Portability and reproducibility gaps

- No root .env.example exists. backend/.env.example and srams-gis/.env.example exist, as do templates inside the nested duplicate project.
- The active backend/app/config.py has been adjusted to load project-local .env files and an explicitly selected SRAMS_ENV_FILE, but default GIS paths still include D:/SRAMS_DATA.
- Other code/scripts contain workstation-specific path assumptions, including the E2E test database location and the Kotlin verification script's JDK path.
- The root .gitignore is only 8 lines and does not cover all local storage/evidence, Android/Gradle output, test artifacts, and nested duplicate content.
- No root .gitattributes or root LICENSE was found.
- The README still contains stale setup instructions, including direct python init_db.py initialization guidance, and does not accurately describe the current model/runtime state.
- Android source has no checked-in Gradle wrapper; JDK 17 alone is not enough to verify an Android build.
- No clean staging ZIP has been created or extracted. ZIP reproducibility is NOT VERIFIED.
- No fresh backend/frontend test suite or clean-extraction build was run for this publication audit.

## File treatment required for a future publication

| Content | Proposed handling |
| --- | --- |
| Source, migration SQL, dependency manifests/lockfiles, templates, tests, scripts, handover reports | Include after secret and portability review |
| node_modules, dist, .gradle, build output, caches | Exclude; document regeneration |
| Actual .env, certificates/keys, database dumps, credentials | Never include |
| Local inspection/test photos and browser artifacts | Exclude unless redistribution rights and privacy are verified |
| Nested duplicate handoff tree and ZIP | Exclude from the published root; retain untouched in the active workspace |
| YOLO weights and RDD showcase image | Hold pending license/redistribution review |
| Pune/OSM-derived pilot data and boundary/LGD assets | Include only with verified source attribution and applicable license notices |

## Gate

Publication remains blocked pending:

1. A clear project license decision and confirmation that it is compatible with the Ultralytics/model licensing.
2. Resolution of the RDD2022 image/model redistribution terms and attribution.
3. A safe staging plan that preserves remote main history and places the active project on the separately requested new-main branch.
4. Completion of portable configuration, README, .gitignore, scripts, security scan, tests, and clean ZIP extraction validation.

