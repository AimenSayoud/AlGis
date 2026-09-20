---
id: R-004
title: "Fit the RQ1 diagnostic error models"
status: todo
priority: critical
progress: 0
assignee: "unassigned"
discipline: "paper"
work_chain: "p6b-validation"
milestone: "M3"
dependencies: ["R-003", "T-003"]
blocks: ["C-002", "P-001"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Model signed and absolute error as a function of slope, canyon ratio, compactness, party walls, size and merged-block status. This is the headline contribution: not that global products fail in a medina, but why.

### Acceptance Criteria

- [x] Predictor count matched to the sample size; truncation stated, not hidden
- [x] `hw_ratio` computed from the reference height to avoid circularity
- [x] Signed-bias OLS with HC3 errors and median regression of absolute error, per source
- [x] Partial-dependence figures for each predictor
- [x] Univariate effects with intervals reported when the sample is small

### Reopened 2026-09-20

Reopened with R-002: this consumed a reference sample that was derived from `h_ens` rather than observed, so its results are circular. Re-run once R-002 has a real reference.
