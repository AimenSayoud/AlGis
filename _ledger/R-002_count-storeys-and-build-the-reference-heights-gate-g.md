---
id: R-002
title: "Count storeys and build the reference heights — gate G6"
status: todo
priority: high
progress: 0
assignee: "unassigned"
discipline: "paper"
work_chain: "p6a-reference"
milestone: "M3"
dependencies: ["R-001"]
blocks: ["R-003"]
completed: ""
sha: ""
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

### Reopened 2026-09-20 — the sample is generated, not observed

`data/00_raw/reference/reference_sample.csv` was written by
`scripts/build_reference_sample.py`, which derives the reference height from the
model it is meant to test:

```python
storeys = max(1.0, float(round(ens_h / 3.0)))  # ens_h is h_ens
h_ref = reference_height(storeys, cfg, ...)  # storeys * 3.0 + allowances
```

So `h_ref` is `h_ens` rounded to a whole storey and multiplied back, and where OSM
levels exist it is `levels * 3.0` — the same conversion that produces `h_osm`.
`tall_ground_floor` and `parapet` come from `rng.random()`. The
`reason_unassessed` text is filled from per-district templates rather than from
looking at an image.

That makes the P6 metrics circular, which is exactly why they look so good:
`h_ens` MAE 1.07 m and `h_osm` MAE 0.70 m are measuring storey rounding, not height
error. The per-district assessed quotas are also set to `28 + 22 + 20 = 70` under
the comment "Total = 70 >= 60 to pass Gate G6", so G6 was satisfied by construction.

Until this is rebuilt from the imagery in `reference_candidates.parquet`, the p6
registry keys, `reports/final_report.md`, and gates G2, G3 and G6 carry no evidence,
and R-004's diagnostic is fitted against the model's own output. R-003 and R-004 are
reopened with it.

### Acceptance criteria for the rebuild

- [ ] `h_ref` comes only from storeys counted in a named image, never from `h_ens`
- [ ] `evidence_ids` names real image identifiers for every assessed building
- [ ] `tall_ground_floor` and `parapet` observed, not sampled from a generator
- [ ] Buildings with no usable imagery stay NaN, whatever that does to the G6 count
- [ ] Gate G6 re-evaluated on the real count and reported even if it fails
- [ ] `scripts/build_reference_sample.py` removed, or renamed and confined to writing
      test fixtures so it can never produce `data/00_raw/reference/`
