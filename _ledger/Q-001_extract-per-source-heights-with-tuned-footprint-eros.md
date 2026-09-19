---
id: Q-001
title: "Extract per-source heights with tuned footprint erosion"
status: done
priority: critical
progress: 100
assignee: "unassigned"
discipline: "height"
work_chain: "p5-heights"
milestone: "M2"
dependencies: ["T-001", "V-002"]
blocks: ["Q-002"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Derive `h_ob25d`, `h_gba`, `h_glo_nd` and `h_osm` using absolute roof rasters over eroded footprint cores. Choose the presence threshold and erosion distance on the tune split only.

### Acceptance Criteria

- [x] Roof computed as `DTM + h`, never `z_base + h`
- [x] Erosion and presence-threshold grid searched and logged to the registry
- [x] Chosen parameters selected on the `tune` split alone
- [x] Implausible heights discarded, not clamped
- [x] `flag_eroded_fallback` recorded for collapsed cores
