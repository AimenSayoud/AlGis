---
id: C-002
title: "Produce VHR stereo heights and re-run the diagnostics — gate G4"
status: todo
priority: medium
progress: 0
assignee: "unassigned"
discipline: "height"
work_chain: "p10-vhr"
milestone: "M4"
dependencies: ["C-001", "R-004"]
blocks: []
completed: ""
sha: ""
pm-task: true
---

### Objective

If VHR stereo is granted, run CARS then Bulldozer, co-register to GLO-30 on stable ground, derive `h_vhr` with the same eroded-core logic, validate it against the street-level and ICESat-2 references, then re-run P6b with a dense reference.

### Acceptance Criteria

- [ ] Raw imagery never leaves `data/00_raw/vhr/`
- [ ] Co-registration shift reported and checked against ICESat-2 ground photons
- [ ] `h_vhr` validated against street-level and ICESat-2 before being used as a reference
- [ ] RQ1 models refitted with the full predictor set on the dense reference
- [ ] All VHR-derived outputs confined to the `_research` variant
