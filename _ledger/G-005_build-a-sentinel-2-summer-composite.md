---
id: G-005
title: "Build a Sentinel-2 summer composite"
status: done
priority: low
progress: 100
assignee: "unassigned"
discipline: "data"
work_chain: "p1-acquisition"
milestone: "M2"
dependencies: ["S-004"]
blocks: []
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Load a cloud-masked summer median from STAC at 10 m for AOI drawing context, roof tinting in P8 and visual QA.

### Acceptance Criteria

- [x] `data/00_raw/sentinel2/` composite written, item ids recorded in the manifest notes
- [x] Cloud cover under the configured maximum
