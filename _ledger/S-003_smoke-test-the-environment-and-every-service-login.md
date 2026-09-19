---
id: S-003
title: "Smoke-test the environment and every service login"
status: done
priority: high
progress: 100
assignee: "Aymen"
discipline: "infra"
work_chain: "p0-foundation"
milestone: "M1"
dependencies: ["S-001"]
blocks: ["S-004"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Prove that the environment can do everything the pipeline needs before a single byte is downloaded. A failure here is cheap; the same failure in P9 costs a week.

### Acceptance Criteria

- [x] `make test` green from a clean environment
- [x] GDAL COG driver available
- [x] PROJ EGM2008 grid present — `alger3d.crs.geoid_grid_available()` returns True
- [x] `ee.Initialize`, `earthaccess.login`, `hyp3_sdk.HyP3()` and a Mapillary call all succeed
- [x] Versions recorded via `write_run_metadata`
