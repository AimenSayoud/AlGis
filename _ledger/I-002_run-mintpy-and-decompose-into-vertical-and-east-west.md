---
id: I-002
title: "Run MintPy and decompose into vertical and east-west velocity — gate G5"
status: todo
priority: medium
progress: 0
assignee: "unassigned"
discipline: "insar"
work_chain: "p9-insar"
milestone: "M4"
dependencies: ["I-001"]
blocks: ["I-003"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Run SBAS per geometry, resample both velocity fields onto a common grid, mask by coherence and layover/shadow, then decompose into `v_up` and `v_east` with propagated uncertainties.

### Acceptance Criteria

- [ ] Reference point on stable ground, chosen by coherence and away from slopes
- [ ] Layover and shadow masks applied from the geometry files
- [ ] Decomposition sign convention verified against `tests/test_insar.py`
- [ ] Gate G5: share of buildings with valid points in both geometries against the 30 % target
- [ ] Per-building `v_up`, `v_east` and `n_insar_pts` written
