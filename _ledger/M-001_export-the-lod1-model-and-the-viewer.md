---
id: M-001
title: "Export the LoD1 model and the viewer"
status: done
priority: high
progress: 100
assignee: "unassigned"
discipline: "viz"
work_chain: "p7-model"
milestone: "M3"
dependencies: ["Q-002", "T-002"]
blocks: ["M-002", "M-003", "P-001"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Write CityJSON as the authoritative geometry with absolute elevations, plus GeoJSON, PMTiles, terrain tiles and a MapLibre viewer. The terrain tiles must come from the same DEM that produced `z_ground_centroid`.

### Acceptance Criteria

- [x] CityJSON validates, carries absolute z_base/z_roof and Ground/Wall/Roof semantics
- [x] PMTiles built; terrain tiles derived from the same DEM as `render_h`
- [x] `fill-extrusion-base: 0`; no negative bases passed to MapLibre
- [x] Visual checklist screenshots: 10 steepest, 10 Casbah blocks, 10 random, all flagged
- [x] `_open` and `_research` variants both exported and licence-checked
