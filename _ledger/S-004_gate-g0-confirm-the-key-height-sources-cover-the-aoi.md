---
id: S-004
title: "Gate G0 — confirm the key height sources cover the AOI"
status: todo
priority: high
progress: 0
assignee: "unassigned"
discipline: "data"
work_chain: "p0-foundation"
milestone: "M1"
dependencies: ["S-002", "S-003"]
blocks: ["G-001", "G-002", "G-003", "G-004", "G-005", "G-006"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Check that Google Open Buildings 2.5D returns pixels and that a GlobalBuildingAtlas tile exists for the AOI. If either is empty the source is dropped now, with an ADR, rather than discovered missing in P5.

### Acceptance Criteria

- [ ] Earth Engine `reduceRegion` count over the AOI is greater than zero for the 2023 mosaic
- [ ] The GBA tile covering the AOI is located and its licence text recorded
- [ ] Gate G0 outcome written to the registry and to `docs/phase_log.md`
