---
id: V-005
title: "Inspect the Overture shape attributes we already downloaded"
status: done
priority: medium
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

P3 reduces the footprint layer to `buildings[["bid", "geometry"]]`. The Overture
buildings schema carries `height`, `num_floors`, `roof_shape`, `roof_material`,
`roof_height`, `facade_material` and `facade_color`, conflated from OSM, Esri,
Microsoft and Google Open Buildings. None of it has been looked at, although
`data/00_raw/overture/buildings.parquet` has been on disk since P1.

`num_floors` where present probably derives from the same OSM tags that already feed
`h_osm`, so it is unlikely to be independent — that needs checking rather than
assuming. `roof_shape` would be genuinely new, and is the only route to district-aware
roof form before VHR imagery arrives.

Either outcome is useful. Thin coverage over a North African medina is itself a
finding about Overture's attribute reach, worth one line in the paper.

See `docs/plan/05_REALISM_AND_DATA_PLAN.md` for how this fits the whole.

### Acceptance Criteria

- [x] Non-null counts reported for every Overture shape attribute over the AOI
- [x] Overlap between Overture `num_floors` and OSM `building:levels` measured, to establish whether it is an independent source
- [x] `roof_shape` coverage per district written to the registry
- [x] If coverage is usable, roof form driven by it — and only by it; never inferred from district
- [x] If coverage is empty, recorded as a finding rather than quietly dropped

