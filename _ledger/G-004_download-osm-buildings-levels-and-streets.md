---
id: G-004
title: "Download OSM buildings, levels and streets"
status: todo
priority: medium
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

Fetch OSM buildings with `building:levels` and the street network via Overpass. Levels are a weak height source but an independent one; streets provide context for the `w_gap` interpretation.

### Acceptance Criteria

- [ ] Raw Overpass JSON saved and registered under ODbL
- [ ] `p1.osm.n_buildings` and `p1.osm.n_with_levels` in the registry
