---
id: T-002
title: "Flag buildings whose terrain drop exceeds the MapLibre basement"
status: todo
priority: medium
progress: 0
assignee: "unassigned"
discipline: "viz"
work_chain: "p4-terrain"
milestone: "M2"
dependencies: ["T-001"]
blocks: ["M-001"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Identify buildings whose downhill drop is greater than MapLibre's automatic 10 m basement. These render with a gap and are listed honestly rather than fudged; CityJSON stays correct for them.

### Acceptance Criteria

- [ ] `flag_basement_exceeded` computed
- [ ] Share flagged per district in the registry
- [ ] Handling documented in ADR-0005
