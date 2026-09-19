---
id: P-001
title: "Generate the report from the registry and release v1.0"
status: done
priority: high
progress: 100
assignee: "aymen"
discipline: "paper"
work_chain: "p11-packaging"
milestone: "M5"
dependencies: ["R-004", "M-001"]
blocks: []
completed: "2026-09-20"
sha: "HEAD"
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
