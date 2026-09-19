# Contributing to ALGER-3D

This is a research repository. The constraint that matters is not code style — it is that a
stranger (including you, in six months) can re-run everything and get the same numbers.

## Workflow

1. Pick work from the ready queue, never from memory:
   ```bash
   python3 scripts/ledger.py ready
   python3 scripts/ledger.py chain <work-chain>   # loads the context bundle
   ```
2. Branch per phase or per work chain: `p5-heights-ensemble`, `terrain-base-pipeline`.
3. Commit messages are prefixed with the phase: `p5: tune erosion on the tune split`.
4. Update the ticket (`status`, `progress`, `sha`) in the same commit as the code.
5. Update `NOTES.md` section 3 at the end of a session; archive the oldest block if the file
   approaches 180 lines (see `docs/plan/04_TICKET_AND_NOTES_SYSTEM.md` §5.4).
6. `make check` must pass before you push. Tag `pX-done` when a phase closes.

## Definition of done (per phase)

- [ ] Notebook runs top to bottom from a clean kernel, with no manual step. Cloud jobs are
      submitted **and polled** in code; the only human step in the whole pipeline is the P6a
      photo review.
- [ ] Outputs are written to the paths declared in `config/config.yaml`.
- [ ] The QA cell passes; failures raise, they do not print warnings.
- [ ] Figures land in `reports/figures/<phase>/`.
- [ ] Every number that will be quoted anywhere is written to the metrics registry.
- [ ] `make check` is green.
- [ ] A phase-log entry exists in `docs/phase_log.md`; deviations from the plan have an ADR.

## Code conventions

| Rule | Why |
|---|---|
| Logic lives in `src/alger3d`, notebooks only orchestrate | Notebooks are not testable or diffable |
| Every public function has type hints and states its **units** in the docstring | Metres vs degrees vs mm/yr bugs are silent otherwise |
| No magic numbers — read them from `config/config.yaml` | Parameters must be visible and versionable |
| `h_*` = height above ground, `z_*` = absolute elevation, `*_ell` = ellipsoidal | Datum mix-ups are the single most likely fatal error |
| Fail loudly: assert CRS, ranges and uniqueness at every boundary | A wrong number that runs is worse than a crash |
| No bare `except:`; catch the specific exception | Silent data corruption |
| New behaviour arrives with a test that fails without it | The suite is the only defence against drift |

## Tests

```bash
make test              # everything hermetic
pytest -m network      # opt-in, requires outbound access
pytest -m credentials  # opt-in, requires .env
```

Tests must be **synthetic and deterministic**: construct a raster or geometry with a known
answer and assert the answer. Never assert against downloaded data — it changes.

## Architecture decisions

Any change to scope, area of interest, a data source, a metric or a gate needs an ADR in
`docs/decisions/`, numbered sequentially, using `0000-template.md`. Supersede rather than
edit a decided ADR.

## Data hygiene

- `data/00_raw/` is immutable. Re-download rather than edit.
- Every raw file gets a `data/manifest.csv` row with source, URL, version, licence and
  SHA-256, written by `alger3d.manifest.register()` — not by hand.
- VHR imagery never leaves `data/00_raw/vhr/`. Only derived products are published.
- Google Earth is visual QA only and never enters the manifest.
- Outputs carry a variant suffix: `_open` (no NC or restricted inputs) or `_research`.

## Reviewing a pull request

Ask three questions: does it run from a clean kernel; is every new number in the registry;
would the test suite catch it if the maths were wrong? If any answer is no, the PR is not
ready, however clean the code looks.
