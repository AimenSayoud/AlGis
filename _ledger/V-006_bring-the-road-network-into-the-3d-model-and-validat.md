---
id: V-006
title: "Bring the road network into the 3D model and validate w_gap against it"
status: todo
priority: high
progress: 0
assignee: "unassigned"
discipline: "vector"
work_chain: "p3-footprints"
milestone: "M3"
dependencies: ["V-002"]
blocks: []
completed: ""
sha: ""
pm-task: true
---

### Objective

The OSM street network was downloaded in P1, is parsed into an `osm_streets`
layer by `scripts/export_qgis_showcase.py`, and appears in the QGIS project. It has
never reached the 3D model.

In most cities roads are context. In the Casbah they are the subject: the quarter's
structure is its alley network, tagged `highway=steps`, `footway` and `pedestrian`,
1.5-3 m wide. A model showing the buildings without the alleys between them omits
what makes the medina a medina.

There is a research result attached to this, not only a rendering one. The tagged
street width and the measured `w_gap` are independent estimates of the same
quantity, and `w_gap` currently has no validation at all. Comparing them tests the
morphometric that carries the canyon-ratio predictor in RQ1.

See `docs/plan/05_REALISM_AND_DATA_PLAN.md` for how this fits the whole.

### Acceptance Criteria

- [ ] Street centrelines draped on the terrain and rendered in the viewer
- [ ] Ways widened to LoD1 surfaces by class where no `width` tag exists, with the assumed widths recorded in the data dictionary as assumptions
- [ ] Casbah `steps` and `footway` ways rendered distinctly — they are the alley network
- [ ] `w_gap` compared against tagged and inferred street width, per district, with n and a confidence interval
- [ ] Disagreements mapped, not averaged away
- [ ] Result written to the registry; `w_gap`'s meaning in the data dictionary updated with what the comparison showed
- [ ] Viewers and CityJSON regenerated so the exported model carries the change
