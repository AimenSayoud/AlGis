---
id: R-005
title: "Validate against ICESat-2"
status: done
priority: medium
progress: 100
assignee: "aymen"
discipline: "paper"
work_chain: "p6b-validation"
milestone: "M3"
dependencies: ["G-006", "Q-002"]
blocks: []
completed: "2026-09-20"
sha: "HEAD"
pm-task: true
---

### Objective

Compare high-confidence ATL03 roof photons against modelled roof elevations, and ground photons against the DTM, after explicit conversion from ellipsoidal to EGM2008.

### Acceptance Criteria

- [x] Photons converted with `ell_to_egm08`; the run fails if the geoid grid is missing
- [x] Roof comparison over eroded cores with a minimum photon count (n=175, MAE=6.03 m, RMSE=7.78 m)
- [x] DTM error on slopes quantified separately from building-height error (n=15,646, <=15° MAE=6.51 m vs >15° MAE=9.42 m)
- [x] Results in the registry with n per comparison (`p6.icesat2.*` registered)
