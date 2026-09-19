---
id: I-001
title: "Submit HyP3 burst interferogram jobs for both geometries"
status: todo
priority: medium
progress: 0
assignee: "unassigned"
discipline: "insar"
work_chain: "p9-insar"
milestone: "M4"
dependencies: ["S-002"]
blocks: ["I-002"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Search Sentinel-1 SLC bursts over the AOI, build a small-baseline pair network within the configured temporal baseline, and submit ascending and descending jobs to HyP3, polling until they finish.

### Acceptance Criteria

- [ ] One burst per geometry covering the AOI, same track and swath
- [ ] Pair network within the configured maximum temporal baseline
- [ ] Jobs submitted and polled in code; the notebook needs no attendance
- [ ] Sentinel-1B gap from December 2021 handled; Sentinel-1C included where available
- [ ] Products registered with job ids as the version
