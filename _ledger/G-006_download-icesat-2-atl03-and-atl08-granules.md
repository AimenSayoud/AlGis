---
id: G-006
title: "Download ICESat-2 ATL03 and ATL08 granules"
status: done
priority: medium
progress: 100
assignee: "unassigned"
discipline: "data"
work_chain: "p1-acquisition"
milestone: "M2"
dependencies: ["S-004"]
blocks: ["R-005"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Search and download every ATL03/ATL08 granule crossing the AOI. Coverage will be sparse — a few tracks — which is why this validates the other references rather than replacing them.

### Acceptance Criteria

- [x] Granules downloaded to `data/00_raw/icesat2/` and registered
- [x] `p1.icesat2.n_granules` in the registry
- [x] Expected sparseness noted in the phase log
