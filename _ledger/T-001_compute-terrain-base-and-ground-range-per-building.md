---
id: T-001
title: "Compute terrain base and ground range per building"
status: done
priority: critical
progress: 100
assignee: "unassigned"
discipline: "terrain"
work_chain: "p4-terrain"
milestone: "M2"
dependencies: ["H-001", "V-001"]
blocks: ["Q-001", "T-002", "T-003"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Sample terrain along each densified footprint boundary and derive `z_base` (low quantile), `z_min`, `z_max`, `z_ground_centroid` and `ground_range`, for both the research and open DTM variants.

### Acceptance Criteria

- [x] `z_base` finite for 100 % of buildings
- [x] `z_base <= z_ground_centroid` for at least 99 %
- [x] `ground_range` and `slope_deg` attached per building
- [x] `tests/test_terrain.py` green, including the 25 % synthetic slope
- [x] Median `ground_range` per district in the registry
