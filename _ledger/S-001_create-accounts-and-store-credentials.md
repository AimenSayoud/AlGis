---
id: S-001
title: "Create accounts and store credentials"
status: todo
priority: critical
progress: 0
assignee: "unassigned"
discipline: "infra"
work_chain: "p0-foundation"
milestone: "M1"
dependencies: []
blocks: ["S-002", "S-003"]
completed: ""
sha: ""
pm-task: true
---

### Objective

Register for every remote service the pipeline depends on and place the tokens in a git-ignored `.env`. Nothing downstream can run until this is done, and no credential may ever reach a commit.

### Acceptance Criteria

- [ ] Google Earth Engine non-commercial Cloud project created; project id in `.env`
- [ ] Copernicus Data Space Ecosystem account active
- [ ] NASA Earthdata account active (also authenticates ASF and HyP3)
- [ ] ESA EO Sign-In account created for the Third Party Missions proposal
- [ ] Mapillary client access token issued
- [ ] `cp config/secrets.example.env .env` completed and `.env` confirmed git-ignored
