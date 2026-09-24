---
id: G-007
title: "Check TanDEM-X 12 m availability and apply if open"
status: done
priority: high
progress: 100
assignee: "Aymen"
discipline: "data"
work_chain: "p1-acquisition"
milestone: "M4"
dependencies: ["S-002"]
blocks: ["T-003"]
completed: "2026-09-24"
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

### AO Audit Findings (Checked 2026-09-24)

- **12 m & 30 m TanDEM-X DEM:** Evaluated continuously under scientific proposal via the
  [TanDEM-X Science Service System](https://tandemx-science.dlr.de). However, a mandatory
  data delivery / service fee applies to proposals submitted after 2016-12-07.
- **Freely available products:** TanDEM-X 90 m DEM and 30 m Edited DEM (EDEM) / DEM Change
  Maps (DCM) are freely accessible via DLR EOC Geoservice registration.
- **Decision:** As 90 m is too coarse and 12 m entails non-zero fees, primary sub-meter terrain
  resolution relies on **Track C (VHR satellite stereo via CARS/Bulldozer at 0.5 m)**, which has
  already been formally requested through the zero-fee ESA TPM proposal (`C-001`).

### Acceptance Criteria

- [x] Current AO status confirmed, and whether submissions are accepted outside an AO
- [ ] If open: proposal submitted covering the AOI, citing RQ1 and T-003
- [x] If closed or fee-restricted: recorded as unavailable/restricted with the date checked, and T-003's fallback stated (Track C VHR stereo at 0.5 m)
- [ ] If granted: P2 and P4 re-run on the 12 m DTM and the T-003 statistics recomputed against it
- [ ] FABDEM, GLO-30 and TanDEM-X compared at the same points against ICESat-2 ground photons
