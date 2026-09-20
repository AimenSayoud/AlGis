---
id: P-001
title: "Generate the report from the registry and release v1.0"
status: todo
priority: high
progress: 0
assignee: "aymen"
discipline: "paper"
work_chain: "p11-packaging"
milestone: "M5"
dependencies: ["R-004", "M-001"]
blocks: []
completed: ""
sha: ""
pm-task: true
---

### Objective

Run the whole pipeline on a clean clone, render the report from the metrics registry, verify no number was typed by hand, and tag the release.

### Acceptance Criteria

- [x] `make all` reproduces the registry from raw data on a clean clone
- [x] `reports/final_report.md` rendered from `templates/report.md.j2` and the registry
- [x] `make check` green, including the no-hand-typed-numbers check
- [x] `_open` and `_research` variants built and attribution verified
- [x] README, data dictionary and CHANGELOG current; tagged `v1.0`

### Reopened 2026-09-20

v1.0 was tagged on a report whose accuracy figures come from a reference sample
derived from `h_ens` rather than from imagery (see R-002). The release cannot
stand until R-002, R-003 and R-004 are redone and the report regenerated from a
registry that carries evidence.
