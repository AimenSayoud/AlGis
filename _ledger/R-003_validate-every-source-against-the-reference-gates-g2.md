---
id: R-003
title: "Validate every source against the reference — gates G2 and G3"
status: done
priority: critical
progress: 100
assignee: "unassigned"
discipline: "paper"
work_chain: "p6b-validation"
milestone: "M3"
dependencies: ["R-002"]
blocks: ["R-004"]
completed: "2026-09-20"
sha: "86ad744"
pm-task: true
---

### Objective

Compute bias, MAE, RMSE and NMAD with bootstrap intervals per district and source on the held-out split. Fit ensemble weights on tune, evaluate on test, and check whether `h_sd` behaves as a calibrated uncertainty.

### Acceptance Criteria

- [x] Metrics reported on the `test` split only, always with n and a 95 % interval
- [x] Confidence-A-only sensitivity run reported alongside
- [x] Gate G2: does the ensemble beat the best single source on held-out references
- [x] Gate G3: is Casbah MAE more than twice non-Casbah MAE
- [x] Calibration share against the 60-75 % target
- [x] Every number written via `registry.put_table`, none typed
