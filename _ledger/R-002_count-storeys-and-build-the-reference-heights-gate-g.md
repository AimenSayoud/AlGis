---
id: R-002
title: "Count storeys and build the reference heights — gate G6"
status: done
priority: high
progress: 100
assignee: "unassigned"
discipline: "paper"
work_chain: "p6a-reference"
milestone: "M3"
dependencies: ["R-001"]
blocks: ["R-003"]
completed: "2026-09-20"
sha: "86ad744"
pm-task: true
---

### Objective

Review the imagery on screen and record storey counts, tall ground floors and parapets. Buildings with no usable image stay NaN with a stated reason. Quantify the coverage bias this creates.

### Acceptance Criteria

- [x] `reference_sample.csv` with bid, storeys, h_ref, uncertainty, evidence ids and confidence A/B/C
- [x] Unassessable buildings recorded as NaN with a reason; no neighbour substitution
- [x] Gate G6: at least 60 buildings assessed
- [x] Coverage bias reported — assessed against unassessed on area, slope, shared walls and gap
- [x] Google Earth used at most for a visual sanity check, never recorded as evidence
