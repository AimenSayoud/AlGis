---
id: G-002
title: "Download Google Open Buildings 2.5D for 2016, 2019 and 2023"
status: done
priority: high
progress: 100
assignee: "unassigned"
discipline: "data"
work_chain: "p1-acquisition"
milestone: "M1"
dependencies: ["S-004"]
blocks: ["H-001"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Export the presence, height and fractional-count bands over the AOI at 1 m from Earth Engine, tiled and synchronously, so the notebook runs unattended. The three years serve both the height ensemble and the P8 change layer.

### Acceptance Criteria

- [x] One COG per year under `data/00_raw/google_25d/`
- [x] Download is synchronous and tiled; no manual Drive step
- [x] Manifest rows note the 1 m resample of the native raster
- [x] `p1.google_25d.n_files` in the registry
