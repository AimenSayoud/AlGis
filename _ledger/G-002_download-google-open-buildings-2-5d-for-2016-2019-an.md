---
id: G-002
title: "Download Google Open Buildings 2.5D for 2016, 2019 and 2023"
status: todo
priority: high
progress: 0
assignee: "unassigned"
discipline: "data"
work_chain: "p1-acquisition"
milestone: "M1"
dependencies: ["S-004"]
blocks: ["H-001"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Export the presence, height and fractional-count bands over the AOI at 1 m from Earth Engine, tiled and synchronously, so the notebook runs unattended. The three years serve both the height ensemble and the P8 change layer.

### Acceptance Criteria

- [ ] One COG per year under `data/00_raw/google_25d/`
- [ ] Download is synchronous and tiled; no manual Drive step
- [ ] Manifest rows note the 1 m resample of the native raster
- [ ] `p1.google_25d.n_files` in the registry
