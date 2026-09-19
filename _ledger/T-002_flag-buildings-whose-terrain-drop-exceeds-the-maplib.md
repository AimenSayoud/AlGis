---
id: T-002
title: "Flag buildings whose terrain drop exceeds the MapLibre basement"
status: done
priority: medium
progress: 100
assignee: "unassigned"
discipline: "viz"
work_chain: "p4-terrain"
milestone: "M2"
dependencies: ["T-001"]
blocks: ["M-001"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Identify buildings whose downhill drop is greater than MapLibre's automatic 10 m basement. These render with a gap and are listed honestly rather than fudged; CityJSON stays correct for them.

### Acceptance Criteria

- [x] `flag_basement_exceeded` computed
- [x] Share flagged per district in the registry
- [x] Handling documented in ADR-0005
