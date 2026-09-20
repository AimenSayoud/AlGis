---
id: V-004
title: "Keep interior rings and every MultiPolygon part"
status: done
priority: high
progress: 100
assignee: "Aymen"
discipline: "vector"
work_chain: "p3-footprints"
milestone: "M2"
dependencies: ["V-001"]
blocks: []
completed: "2026-09-20"
sha: ""
pm-task: true
---

### Objective

`scripts/export_canvas_25d.py` takes `exterior = coords[0]` for a Polygon and
`coords[0][0]` for a MultiPolygon. Interior rings are discarded, and every part of a
MultiPolygon after the first is discarded with them.

This loses the defining feature of the local typology. The Casbah house is a
courtyard house: rooms on staggered levels around a central open court, entered
indirectly from the alley. Merged Casbah blocks — 6 % of Casbah footprints carry
`flag_merged_block` — are exactly where interior rings should be present. Filling
them in with roof replaces the courtyard with a slab.

The same two lines silently drop buildings stored as multiple parts. Nothing logs
how many, so the scale of the loss is currently unknown.

See `docs/plan/05_REALISM_AND_DATA_PLAN.md` for how this fits the whole.

### Acceptance Criteria

- [x] Interior rings carried from Overture through P3 to the exporters
- [x] Roofs rendered with an even-odd fill so courtyards read as open
- [x] Wall faces generated for interior rings — a courtyard has walls
- [x] CityJSON ground and roof surfaces emit inner rings
- [x] Count of footprints with interior rings, and of multi-part footprints, in the registry
- [x] A test with a synthetic ring-with-hole footprint asserting the hole survives export
- [x] Viewers and CityJSON regenerated so the exported model carries the change

