# SRAMS GitHub Publication Report

Audit date: 2026-12-11  
Requested repository: https://github.com/vishwasvala261/SRAMS  
Requested branch: new-main (interpreting “new main” as a hyphenated Git branch; Git branch names cannot contain spaces)

## Result

NOT PUBLISHED — BLOCKED

No branch or commit was created. No push, force push, reset, or deletion was attempted.

## Remote verification

- Repository is public and reachable.
- Existing main: e6c157c56bfb52c98c675aa23e036b5401483184.
- Existing remote branches: citizen-android, main, pmc-map-data, srams1-integration-handoff, and srams-app.
- main has an established SRAMS history. Compared with srams1-integration-handoff, it is four commits ahead and one behind. These histories diverge at 5b99b2ec186447a8cf6813fdfff3c5c727d9d4fb.
- The active project directory has no Git metadata, so its ancestry and exact relationship to remote main cannot be established from local history.
- The new new-main branch has not been created. A future attempt must start from verified remote history and preserve existing main; it must not replace main.

## Validation status

| Check | Result |
| --- | --- |
| Active file inventory | VERIFIED — 4,451 files / 121,336,761 bytes total; 760 files / 37,154,584 bytes after excluding generated/build/local storage categories |
| Required handover reports | VERIFIED PRESENT |
| Secret pattern scan | PRELIMINARY — no targeted matches in scanned text files; history and binaries not scanned |
| Portable root .env.example | NOT VERIFIED — missing |
| Root .gitignore / .gitattributes | NOT READY — incomplete .gitignore; .gitattributes missing |
| Project license and model/data redistribution | BLOCKED — owner decision and source terms required |
| Backend tests / frontend tests and build | NOT RUN in this publication pass |
| Android build | NOT VERIFIED — no Gradle wrapper or configured Android SDK |
| Clean staging ZIP and extraction test | NOT RUN |
| Remote tree verification after publish | NOT APPLICABLE — nothing was published |
| Aiven/database writes, migrations, imports, backfill | NONE |

## Files included/excluded

- Files included in a published branch: 0.
- Previously ignored files included: 0.
- No assets were deleted or removed from the active project.
- A future package should exclude dependencies/build caches, local inspection/evidence photos, the nested duplicate project and archive, actual .env/certificates/keys, and database dumps.
- YOLO weights and RDD sample image remain on hold until licensing is resolved.

## Required before publication can resume

1. Choose and document the SRAMS project license, including compatibility with the AGPL-3.0 Ultralytics/model components.
2. Confirm redistribution terms and attribution for the RDD2022 model/sample, OSM pilot data, Pune boundary, and LGD data. Exclude any asset whose rights remain unclear.
3. Approve preserving the existing remote main and creating new-main from verified history.
4. Finish portable environment defaults, root .env.example, .gitignore, .gitattributes, startup/verification scripts, and README.
5. Complete the security review, relevant tests/builds, staging inventory, and ZIP extraction validation.
6. Only then stage and publish a reviewed commit to new-main, followed by remote tree verification.

No claim is made that the project is currently reproducible from a ZIP or ready for publication.

