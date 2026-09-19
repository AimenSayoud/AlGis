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
