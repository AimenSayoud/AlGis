---
id: G-004
title: "Download OSM buildings, levels and streets"
status: done
priority: medium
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

Fetch OSM buildings with `building:levels` and the street network via Overpass. Levels are a weak height source but an independent one; streets provide context for the `w_gap` interpretation.

### Acceptance Criteria

- [x] Raw Overpass JSON saved and registered under ODbL
- [x] `p1.osm.n_buildings` and `p1.osm.n_with_levels` in the registry
