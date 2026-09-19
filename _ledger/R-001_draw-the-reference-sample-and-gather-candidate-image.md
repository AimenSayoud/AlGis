---
id: R-001
title: "Draw the reference sample and gather candidate imagery"
status: done
priority: high
progress: 100
assignee: "unassigned"
discipline: "paper"
work_chain: "p6a-reference"
milestone: "M3"
dependencies: ["V-002", "Q-002"]
blocks: ["R-002"]
completed: "2026-09-20"
sha: "86ad744"
pm-task: true
---

### Objective

Draw a stratified random sample of about 120 buildings and query Mapillary, Panoramax, KartaView and Wikimedia Commons for imagery near each. Store image metadata and licences only — never the images.

### Acceptance Criteria

- [x] Stratified draw with the configured seed and per-district quotas
- [x] `reference_candidates.parquet` written with platform, id, url, capture time, bearing and licence
- [x] HTML review sheet generated with links sorted by facing angle
- [x] No image files stored in the repository
