---
id: G-001
title: "Download Overture footprints"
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

Fetch Overture `building` features for the buffered AOI bounding box and register them with full provenance. Overture is the primary footprint layer and its GERS id becomes `bid` everywhere downstream.

### Acceptance Criteria

- [ ] `data/00_raw/overture/buildings.parquet` exists and intersects the AOI
- [ ] Manifest row written by `alger3d.manifest.register` with release version and ODbL licence
- [ ] `p1.overture.n_features` in the registry
