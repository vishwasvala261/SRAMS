# File Consolidation Report

**Date:** 2026-12-11

## Release source and destination

- Source: authoritative `SRAMS-main-final\SRAMS-main` project.
- Destination: a separate `SRAMS_GITHUB_RELEASE` directory in the workspace.
- Initial copy: 465 files, 8,512,384 bytes; source and destination remained separate.
- No external files were consolidated. In particular, no `.env`, CA certificate, virtual environment, database dump, generated cache, or local database data was copied.
- The final release tree contains additional portability/setup documentation and scripts added only inside the release directory.

## Exclusions

Generated `node_modules`, `dist`, caches and build outputs are excluded from Git. Private configuration, certificates, local GIS/storage data, database dumps, and machine-learning weights are excluded. YOLO weights and the showcase photo were omitted because redistribution rights were not established; `backend/ai_models/README.md` documents how an operator may supply an authorized model.

## Preservation result

No source or backup files were deleted, overwritten, or moved. The release worktree is the only tree used for publication.

