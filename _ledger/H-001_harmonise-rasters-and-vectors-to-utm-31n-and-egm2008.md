---
id: H-001
title: "Harmonise rasters and vectors to UTM 31N and EGM2008"
status: done
priority: high
progress: 100
assignee: "unassigned"
discipline: "terrain"
work_chain: "p2-harmonisation"
milestone: "M2"
dependencies: ["G-001", "G-002", "G-003", "G-004"]
blocks: ["T-001", "V-001"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Reproject and clip every layer to the buffered AOI in EPSG:32631, and register each layer's vertical datum explicitly. No 30 m DEM is upsampled to a fine grid.

### Acceptance Criteria

- [x] All rasters clipped and reprojected, written as COGs with nodata -9999
- [x] All vectors clipped and reprojected
- [x] GLO-30 minus FABDEM is near zero on open ground and positive on built areas
- [x] A vertical offset of tens of metres anywhere stops the phase — it means a datum error
- [x] `p2.glo30_minus_fabdem.open_ground_median` and `.built_median` in the registry
