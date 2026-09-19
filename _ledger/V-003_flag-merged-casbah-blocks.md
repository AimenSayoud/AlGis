---
id: V-003
title: "Flag merged Casbah blocks"
status: todo
priority: medium
progress: 0
assignee: "unassigned"
discipline: "vector"
work_chain: "p3-footprints"
milestone: "M2"
dependencies: ["V-002"]
blocks: []
completed: ""
sha: ""
pm-task: true
---

### Objective

Flag large Casbah polygons that are probably several houses captured as one. These break the one-height-per-building assumption, so they become a diagnostic predictor and a block-level analysis unit — never a silent split.

### Acceptance Criteria

- [ ] `flag_merged_block` set per the configured area threshold
- [ ] Share of merged blocks per district in the registry
- [ ] `reports/figures/p3/casbah_merged_blocks.png` saved
