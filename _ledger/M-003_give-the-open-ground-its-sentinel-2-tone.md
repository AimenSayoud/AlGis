---
id: M-003
title: "Give the open ground its Sentinel-2 tone"
status: done
priority: low
progress: 100
assignee: "Aymen"
discipline: "viz"
work_chain: "p8-enrichment"
milestone: "M4"
dependencies: ["M-001"]
blocks: []
completed: "2026-09-24"
sha: ""
pm-task: true
---

### Objective

The ground between buildings renders as one flat colour. The Sentinel-2 summer
composite is already harmonised in `data/01_interim/s2_composite.tif` and already
supplies `roof_hex`, so the surface outside the footprints can carry its real tone —
the harbour, the boulevards, the vegetated slope above Telemly — at 10 m, which is
the right resolution for a surface nobody is measuring.

See `docs/plan/05_REALISM_AND_DATA_PLAN.md` for how this fits the whole.

### Acceptance Criteria

- [x] Terrain grid cells tinted from the S2 composite where not covered by a footprint
- [x] Resolution stated in the viewer: 10 m, and a tone rather than a texture
- [x] No effect on any height or metric — this is display only
