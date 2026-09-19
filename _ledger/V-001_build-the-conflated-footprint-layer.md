---
id: V-001
title: "Build the conflated footprint layer"
status: todo
priority: high
progress: 0
assignee: "unassigned"
discipline: "vector"
work_chain: "p3-footprints"
milestone: "M2"
dependencies: ["H-001"]
blocks: ["T-001", "V-002"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Take Overture as the base, repair geometry, drop slivers, clip to the AOI and assign districts by representative point. Compare against GlobalBuildingAtlas polygons by IoU and flag GBA-only buildings.

### Acceptance Criteria

- [ ] `bid` unique and non-null; all geometries valid
- [ ] Footprints below the minimum area dropped, with the count logged
- [ ] District assigned via representative point, not centroid
- [ ] Overture-GBA IoU match rate in the registry
- [ ] No geometric regularisation applied inside the Casbah
