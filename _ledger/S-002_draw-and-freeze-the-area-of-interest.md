---
id: S-002
title: "Draw and freeze the area of interest"
status: done
priority: critical
progress: 100
assignee: "Aymen"
discipline: "vector"
work_chain: "p0-foundation"
milestone: "M1"
dependencies: ["S-001"]
blocks: ["C-001", "G-007", "I-001", "S-004"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Draw the ~1-2 km² transect covering Bab El Oued, the Casbah and Telemly over OSM and a Sentinel-2 true-colour composite, split it into the three district strata, and freeze both. Every extent downstream derives from these two files, so they change only through an ADR.

### Acceptance Criteria

- [x] `data/00_raw/aoi/aoi.geojson` is a single valid polygon of 1.0-2.5 km²
- [x] `data/00_raw/aoi/districts.geojson` carries a `district` column and tiles the AOI to within 1 %
- [x] `alger3d.aoi.validate_aoi()` passes
- [x] `p0.aoi.area_km2` and `p0.districts.*.area_km2` written to the registry
- [x] ADR-0002 updated with the frozen coordinates and the date
