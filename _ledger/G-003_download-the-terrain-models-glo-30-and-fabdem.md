---
id: G-003
title: "Download the terrain models: GLO-30 and FABDEM"
status: todo
priority: high
progress: 0
assignee: "unassigned"
discipline: "data"
work_chain: "p1-acquisition"
milestone: "M1"
dependencies: ["S-004"]
blocks: ["H-001"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Fetch Copernicus GLO-30 (a DSM, the open variant) and FABDEM (a DTM, the research variant). FABDEM is CC-BY-NC-SA, so its licence class drives the `_open` / `_research` split for everything derived from it.

### Acceptance Criteria

- [ ] GLO-30 tile N36 E003 downloaded and registered as licence_class `open`
- [ ] FABDEM tile N36E003 extracted and registered as licence_class `noncommercial`
- [ ] Both datums confirmed EGM2008 and recorded in `docs/data_dictionary.md`
