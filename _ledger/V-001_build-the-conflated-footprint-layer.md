---
id: V-001
title: "Build the conflated footprint layer"
status: done
priority: high
progress: 100
assignee: "unassigned"
discipline: "vector"
work_chain: "p3-footprints"
milestone: "M2"
dependencies: ["H-001"]
blocks: ["T-001", "V-002", "V-004", "V-005"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Take Overture as the base, repair geometry, drop slivers, clip to the AOI and assign districts by representative point. Compare against GlobalBuildingAtlas polygons by IoU and flag GBA-only buildings.

### Acceptance Criteria

- [x] `bid` unique and non-null; all geometries valid
- [x] Footprints below the minimum area dropped, with the count logged
- [x] District assigned via representative point, not centroid
- [x] Overture-GBA IoU match rate in the registry
- [x] No geometric regularisation applied inside the Casbah
