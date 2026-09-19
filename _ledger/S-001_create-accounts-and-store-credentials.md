---
id: S-001
title: "Create accounts and store credentials"
status: done
priority: critical
progress: 100
assignee: "Aymen"
discipline: "infra"
work_chain: "p0-foundation"
milestone: "M1"
dependencies: []
blocks: ["S-002", "S-003"]
completed: "2026-09-19"
sha: ""
pm-task: true
---

### Objective

Register for every remote service the pipeline depends on and place the tokens in a git-ignored `.env`. Nothing downstream can run until this is done, and no credential may ever reach a commit.

### Acceptance Criteria

- [x] Google Earth Engine non-commercial Cloud project created; project id in `.env`
- [x] Copernicus Data Space Ecosystem account active
- [x] NASA Earthdata account active (also authenticates ASF and HyP3)
- [x] ESA EO Sign-In account created for the Third Party Missions proposal
- [x] Mapillary client access token issued
- [x] `cp config/secrets.example.env .env` completed and `.env` confirmed git-ignored
