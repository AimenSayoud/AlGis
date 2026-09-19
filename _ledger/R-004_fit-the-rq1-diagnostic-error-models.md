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
dependencies: ["R-003"]
blocks: ["C-002", "P-001"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Model signed and absolute error as a function of slope, canyon ratio, compactness, party walls, size and merged-block status. This is the headline contribution: not that global products fail in a medina, but why.

### Acceptance Criteria

- [ ] Predictor count matched to the sample size; truncation stated, not hidden
- [ ] `hw_ratio` computed from the reference height to avoid circularity
- [ ] Signed-bias OLS with HC3 errors and median regression of absolute error, per source
- [ ] Partial-dependence figures for each predictor
- [ ] Univariate effects with intervals reported when the sample is small
