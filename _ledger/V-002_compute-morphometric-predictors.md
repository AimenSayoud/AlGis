---
id: V-002
title: "Compute morphometric predictors"
status: done
priority: high
progress: 100
assignee: "unassigned"
discipline: "vector"
work_chain: "p3-footprints"
milestone: "M2"
dependencies: ["V-001"]
blocks: ["Q-001", "R-001", "V-003", "V-006"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Compute the RQ1 predictor set — area, perimeter, compactness, shared-wall ratio and the street-canyon gap — on the buffered building layer so that edge buildings see their neighbours.

### Acceptance Criteria

- [x] `compactness`, `shared_wall_ratio` and `w_gap` computed on the buffered set
- [x] Casbah shows high shared-wall ratio and small `w_gap` relative to Telemly
- [x] `w_gap` documented as a facing-building distance, not a legal street width
- [x] Per-district medians in the registry
- [x] `tests/test_morphometrics.py` green
