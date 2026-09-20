---
id: G-007
title: "Check TanDEM-X 12 m availability and apply if open"
status: todo
priority: high
progress: 0
assignee: "unassigned"
discipline: "data"
work_chain: "p1-acquisition"
milestone: "M4"
dependencies: ["S-002"]
blocks: ["T-003"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Copernicus GLO-30, the open terrain variant, is itself derived from the TanDEM-X
WorldDEM resampled to 30 m. The 12 m TanDEM-X DEM is the same mission at native
posting, specified at 2 m relative height accuracy on flat terrain, and DLR makes it
free for scientific use by proposal up to 100,000 km². The area of interest is under
2 km².

This is the direct answer to T-003. At 12 m the Casbah would hold roughly 0.6
buildings per DTM pixel instead of 3.8 — the difference between a building sharing a
ground measurement with three neighbours and having one of its own. It also tests
T-003's own conclusion: if the district-invariant 0.3-0.4 m roughness is DEM noise,
a finer DEM from the same sensor should change it.

It is remote-only, consistent with ADR-0003, and follows the same proposal route as
C-001, so the process is already understood.

Caveat to resolve first: the TanDEM-X Science Service System currently advertises no
open Announcement of Opportunity for the 12 m product. The open call is for the 90 m
product, which is useless at this scale.

See `docs/plan/05_REALISM_AND_DATA_PLAN.md` for how this fits the whole.

### Acceptance Criteria

- [ ] Current AO status confirmed, and whether submissions are accepted outside an AO
- [ ] If open: proposal submitted covering the AOI, citing RQ1 and T-003
- [ ] If closed: recorded as unavailable with the date checked, and T-003's fallback stated
- [ ] If granted: P2 and P4 re-run on the 12 m DTM and the T-003 statistics recomputed against it
- [ ] FABDEM, GLO-30 and TanDEM-X compared at the same points against ICESat-2 ground photons
