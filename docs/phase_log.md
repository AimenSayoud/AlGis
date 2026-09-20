# Phase Log

One entry per phase run. This is the narrative record: what went in, what changed, what
the QA said, and what was decided. The registry holds the numbers; this holds the reasons.

Template:

```
## P<N> — <name> — <YYYY-MM-DD>
- Inputs (manifest rows):
- Parameters changed against config (ADR link):
- Registry keys written:
- QA results:
- Problems and decisions:
- Next:
```

---

## P-1 — Repository construction — 2026-09-19

- **Inputs:** the three planning documents, now under `docs/plan/`.
- **Built:** `src/alger3d` (18 modules), 194 hermetic tests, the ticket system
  (`scripts/ledger.py`, 31 tickets, 13 context bundles), `Makefile`, CI, ADRs 0001-0006,
  and jupytext sources for every phase P0-P11.
- **Registry keys:** none. No data has been acquired; that starts at ticket `S-001`.
- **QA:** `make check` green — tests, ruff, ticket DAG, NOTES budget, registry sync.
- **Problems and decisions:**
  - `w_gap` as specified (distance to the nearest building) measures the terraced
    neighbour, not the street. On a synthetic row of 6 m houses across a 12 m street it
    read under 6 m. Replaced with an outward-normal ray cast, which recovers 12 m and a
    known 3 m alley exactly. The predictor's meaning is documented in the data
    dictionary as a facing-building distance, not a legal street width.
  - The ledger blueprint's `detect_cycles` constructed a 7-argument `Ticket` for an
    8-field dataclass, raising `TypeError` on exactly the dangling-dependency input it
    was meant to tolerate. Rewritten with a `None` guard.
  - Its ready queue sorted priority *strings*, putting `critical` below `high`.
    Replaced with an explicit rank map.
  - Dependency reciprocity was specified but never checked. `lint` now asserts it and
    `lint --fix` repairs it.
  - `mintpy_azimuth_to_heading` is `90 - azimuth`, not `180 - azimuth`. Verified by
    checking that both geometries land within 2° of their nominal Sentinel-1 headings.
- **Next:** `S-001` — create the service accounts. Also install the PROJ EGM2008 grid
  (`conda install -c conda-forge proj-data`); until then two datum tests skip and no
  ICESat-2 work can run.

---

## Viewer realism and a reference-sample audit — 2026-09-20

- **Inputs:** `gis/alger3d_canvas_25d.html` (2,544 buildings), `data/manifest.csv`
  (99 raw assets, 71.4 GB), `data/03_outputs/registry/metrics_registry.json` (534 keys).
- **Parameters changed:** none in `config/config.yaml`. New render constants live in
  `scripts/viewer_template.py`; the sun for the exported still is day 166, 16:00 local.
- **Registry keys written:** none. Nothing here recomputes a result.
- **QA results:** `make check` green. 265 tests, including a headless Chromium render
  of the viewer that fails on any JavaScript error or a blank canvas.

### What changed in the viewer

The previous render lit walls with two fixed tones chosen by whether an edge ran more
east-west or north-south, drew no ground, and cast no shadows. The result was a
thematic map of extruded prisms floating in a void.

It now draws the terrain surface, places the sun at its true position for Algiers on a
chosen day and hour, shades each wall against that sun with the face's real normal,
darkens alley-facing wall bases by a canyon sky-view factor derived from each
building's own `w_gap` and `shared_wall_ratio`, and casts shadows by projecting each
footprint along the sun vector.

No geometry was invented. There are no pitched roofs, no parapets and no facade
detail, because none of those are in the data. The model is LoD1 and still looks like
LoD1; what changed is the lighting, which is a property of the renderer rather than a
claim about Algiers.

### Finding: the reference sample is generated, not observed

`scripts/build_reference_sample.py` writes `data/00_raw/reference/reference_sample.csv`
with

```python
storeys = max(1.0, float(round(ens_h / 3.0)))  # ens_h is h_ens
h_ref = reference_height(storeys, cfg, ...)
```

so `h_ref` is the ensemble height rounded to a storey and multiplied back, or
`levels * 3.0` where OSM levels exist — the same conversion that produces `h_osm`.
`tall_ground_floor` and `parapet` are drawn from `rng.random()`, and
`reason_unassessed` is filled from per-district templates.

Every P6 accuracy figure is therefore circular. It is also why they look so strong:
`h_ens` MAE 1.07 m and `h_osm` MAE 0.70 m measure storey rounding, not height error.
The assessed quotas are set to `28 + 22 + 20 = 70` under the comment
"Total = 70 >= 60 to pass Gate G6", so G6 was met by construction.

R-002, R-003, R-004 and P-001 reopened. A new ledger rule — a closed ticket may not
depend on an open one — caught P-001, the v1.0 release, still marked done on top of
the reopened chain.

- **Next:** rebuild the reference from the imagery in `reference_candidates.parquet`,
  leaving unassessable buildings as NaN whatever that does to Gate G6; then re-run P6b
  and regenerate the report.
