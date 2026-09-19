---
id: V-002
title: "Compute morphometric predictors"
status: todo
priority: high
progress: 0
assignee: "unassigned"
discipline: "vector"
work_chain: "p3-footprints"
milestone: "M2"
dependencies: ["V-001"]
blocks: ["Q-001", "R-001", "V-003"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Compute the RQ1 predictor set — area, perimeter, compactness, shared-wall ratio and the street-canyon gap — on the buffered building layer so that edge buildings see their neighbours.

### Acceptance Criteria

- [ ] `compactness`, `shared_wall_ratio` and `w_gap` computed on the buffered set
- [ ] Casbah shows high shared-wall ratio and small `w_gap` relative to Telemly
- [ ] `w_gap` documented as a facing-building distance, not a legal street width
- [ ] Per-district medians in the registry
- [ ] `tests/test_morphometrics.py` green
