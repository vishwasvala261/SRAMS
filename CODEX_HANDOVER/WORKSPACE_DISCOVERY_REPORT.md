# Workspace Discovery Report

**Date:** 2026-12-11  
**Scope:** Read-only discovery of the user's `EDI_1` workspace before preparing the GitHub release.

## Findings

- The authoritative working source is `EDI_1\SRAMS-main-final\SRAMS-main`.
- The original snapshot `EDI_1\SRAMS-main-final\SRAMS-main-orig-backup` and all dated snapshots were left untouched.
- A separate sibling checkout exists at `EDI_1\SRAMS-main\SRAMS-main`; it was not used as a release source.
- Other discovered folders include an older `SRAMS-main (1)` copy, Python virtual environments, temporary pytest data, package caches, an external environment file, and a CA certificate. These were not copied into the release.
- The active source tree has no Git metadata. The release Git repository was created separately and based on the verified remote `main` commit `e6c157c56bfb52c98c675aa23e036b5401483184`.
- No files outside the authoritative active project were selected for consolidation.

## Preservation

The active project, untouched backup, sibling checkout, snapshots, external `.env`, CA certificate, and Python environments were not modified. Release preparation was confined to a separate `SRAMS_GITHUB_RELEASE` directory in the same workspace.

