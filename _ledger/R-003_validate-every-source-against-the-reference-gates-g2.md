---
id: R-003
title: "Validate every source against the reference — gates G2 and G3"
status: todo
priority: critical
progress: 0
assignee: "unassigned"
discipline: "paper"
work_chain: "p6b-validation"
milestone: "M3"
dependencies: ["R-002"]
blocks: ["R-004"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Compute bias, MAE, RMSE and NMAD with bootstrap intervals per district and source on the held-out split. Fit ensemble weights on tune, evaluate on test, and check whether `h_sd` behaves as a calibrated uncertainty.

### Acceptance Criteria

- [ ] Metrics reported on the `test` split only, always with n and a 95 % interval
- [ ] Confidence-A-only sensitivity run reported alongside
- [ ] Gate G2: does the ensemble beat the best single source on held-out references
- [ ] Gate G3: is Casbah MAE more than twice non-Casbah MAE
- [ ] Calibration share against the 60-75 % target
- [ ] Every number written via `registry.put_table`, none typed
