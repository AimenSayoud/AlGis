---
id: M-002
title: "Add roof tint, hillshade and the 2016-2023 change layer"
status: done
priority: low
progress: 100
assignee: "unassigned"
discipline: "viz"
work_chain: "p8-enrichment"
milestone: "M4"
dependencies: ["M-001"]
blocks: []
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Tint roofs from the Sentinel-2 composite, style the hillshade for an Algiers afternoon sun, and add the height-change layer from the 2016 and 2019 Google mosaics.

### Acceptance Criteria

- [x] Roof tint blended with the height palette
- [x] `dh_2016_2023`, `flag_growth` and `flag_new` computed
- [x] Changes below one storey explicitly labelled as noise
- [x] Year toggle working in the viewer
