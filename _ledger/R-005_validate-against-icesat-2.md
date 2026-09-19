---
id: R-005
title: "Validate against ICESat-2"
status: todo
priority: medium
progress: 0
assignee: "unassigned"
discipline: "paper"
work_chain: "p6b-validation"
milestone: "M3"
dependencies: ["G-006", "Q-002"]
blocks: []
completed: ""
sha: ""
pm-task: true
---

### Objective

Compare high-confidence ATL03 roof photons against modelled roof elevations, and ground photons against the DTM, after explicit conversion from ellipsoidal to EGM2008.

### Acceptance Criteria

- [ ] Photons converted with `ell_to_egm08`; the run fails if the geoid grid is missing
- [ ] Roof comparison over eroded cores with a minimum photon count
- [ ] DTM error on slopes quantified separately from building-height error
- [ ] Results in the registry with n per comparison
