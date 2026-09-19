---
id: I-003
title: "Report C-band scatterer positions as exploratory only"
status: todo
priority: low
progress: 0
assignee: "unassigned"
discipline: "insar"
work_chain: "p9-insar"
milestone: "M4"
dependencies: ["I-002"]
blocks: []
completed: ""
sha: ""
pm-task: true
---

### Objective

Compare persistent-scatterer heights against `z_base` and `z_roof` as a scatterer-position analysis. Double bounce at the wall-ground corner dominates at C-band, so this is never presented as a building height.

### Acceptance Criteria

- [ ] Scatterer height distribution reported relative to z_base and z_roof
- [ ] Explicitly framed as scatterer position, not building height
- [ ] No PS-derived height enters the ensemble
