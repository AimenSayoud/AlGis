---
id: V-003
title: "Flag merged Casbah blocks"
status: done
priority: medium
progress: 100
assignee: "unassigned"
discipline: "vector"
work_chain: "p3-footprints"
milestone: "M2"
dependencies: ["V-002"]
blocks: []
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Flag large Casbah polygons that are probably several houses captured as one. These break the one-height-per-building assumption, so they become a diagnostic predictor and a block-level analysis unit — never a silent split.

### Acceptance Criteria

- [x] `flag_merged_block` set per the configured area threshold
- [x] Share of merged blocks per district in the registry
- [x] `reports/figures/p3/casbah_merged_blocks.png` saved
