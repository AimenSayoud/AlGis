---
id: Q-002
title: "Build the height ensemble and gate G1"
status: todo
priority: critical
progress: 0
assignee: "unassigned"
discipline: "height"
work_chain: "p5-heights"
milestone: "M2"
dependencies: ["Q-001"]
blocks: ["M-001", "R-001", "R-005"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Combine the per-source heights into `h_ens` with a spread `h_sd` and support count `n_src`, derive `z_roof` and `render_h`, and evaluate gate G1.

### Acceptance Criteria

- [ ] Median ensemble computed; sources never overwritten
- [ ] `render_h = z_roof - z_ground_centroid` from the same DEM as the terrain tiles
- [ ] Gate G1: share with `n_src >= 2` measured against the 95 % target and recorded
- [ ] Completeness per district in the registry
