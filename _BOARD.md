# ALGER-3D — Command Centre

> Rendered live by Obsidian Dataview. Nothing here is generated into git, so there is
> no static table to drift, no whitespace diff and no merge conflict. The CLI checks the
> data (`python3 scripts/ledger.py lint`); Obsidian draws the board.
>
> Visual dependency graph: `_WORKFLOW.canvas` (regenerate with `make canvas`).

## Ready for execution

Everything these tickets depend on is closed.

```dataview
TABLE priority, discipline, assignee, work_chain, milestone
FROM "_ledger"
WHERE pm-task = true AND status = "todo" AND length(dependencies) = 0
SORT priority DESC, id ASC
```

## In progress

```dataview
TABLE progress + "%" AS Progress, assignee, work_chain, milestone
FROM "_ledger"
WHERE pm-task = true AND status = "in-progress"
SORT priority DESC, id ASC
```

## In review

```dataview
TABLE assignee, work_chain, sha
FROM "_ledger"
WHERE pm-task = true AND status = "review"
SORT id ASC
```

## Blocked

```dataview
TABLE dependencies AS "Waiting on", priority, assignee, milestone
FROM "_ledger"
WHERE pm-task = true AND status = "todo" AND length(dependencies) > 0
SORT milestone ASC, id ASC
```

## Work chains

```dataview
TABLE length(rows) AS Total,
      length(filter(rows, (r) => r.status = "done")) AS Done,
      length(filter(rows, (r) => r.status = "in-progress")) AS Active
FROM "_ledger"
WHERE pm-task = true
GROUP BY work_chain
SORT work_chain ASC
```

## Milestones

| ID | Milestone | Meaning |
|---|---|---|
| M1 | Raw data | Accounts, frozen AOI, every input downloaded and registered |
| M2 | Base model | Harmonised layers, footprints, terrain base, height ensemble (gate G1) |
| M3 | Validated | Reference sample, accuracy metrics, RQ1 diagnostics (gates G2, G3, G6) — publishable on its own |
| M4 | Extended | Enrichment, InSAR deformation, VHR stereo (gates G4, G5) |
| M5 | Released | Clean-clone reproduction, generated report, v1.0 tag |

```dataview
TABLE length(rows) AS Total,
      length(filter(rows, (r) => r.status = "done")) AS Done
FROM "_ledger"
WHERE pm-task = true
GROUP BY milestone
SORT milestone ASC
```

## By discipline

```dataview
TABLE length(rows) AS Total,
      length(filter(rows, (r) => r.status != "done" AND r.status != "cancelled")) AS Open
FROM "_ledger"
WHERE pm-task = true
GROUP BY discipline
SORT discipline ASC
```

## Without Dataview

```bash
python3 scripts/ledger.py ready          # what can be worked on right now
python3 scripts/ledger.py stats          # the tables above, as text
python3 scripts/ledger.py chain p5-heights
python3 scripts/ledger.py lint           # schema, cycles, reciprocity
```
