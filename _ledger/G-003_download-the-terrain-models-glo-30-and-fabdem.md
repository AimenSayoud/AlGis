---
id: G-003
title: "Download the terrain models: GLO-30 and FABDEM"
status: done
priority: high
progress: 100
assignee: "unassigned"
discipline: "data"
work_chain: "p1-acquisition"
milestone: "M1"
dependencies: ["S-004"]
blocks: ["H-001"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Fetch Copernicus GLO-30 (a DSM, the open variant) and FABDEM (a DTM, the research variant). FABDEM is CC-BY-NC-SA, so its licence class drives the `_open` / `_research` split for everything derived from it.

### Acceptance Criteria

- [x] GLO-30 tile N36 E003 downloaded and registered as licence_class `open`
- [x] FABDEM tile N36E003 extracted and registered as licence_class `noncommercial`
- [x] Both datums confirmed EGM2008 and recorded in `docs/data_dictionary.md`
