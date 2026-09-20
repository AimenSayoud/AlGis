"""The ticket system, including regressions for the four bugs found in its blueprint.

The ledger is the project's memory. If it silently mis-sorts the ready queue or accepts
a broken dependency graph, work gets done in the wrong order — a failure that is much
harder to notice than a crash.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import ledger


def write_ticket(directory: Path, ticket_id: str, **overrides) -> Path:
    fields = {
        "id": ticket_id,
        "title": f"Ticket {ticket_id}",
        "status": "todo",
        "priority": "medium",
        "progress": 0,
        "assignee": "unassigned",
        "discipline": "terrain",
        "work_chain": "chain-a",
        "milestone": "M1",
        "dependencies": [],
        "blocks": [],
        "completed": "",
        "sha": "",
    }
    fields.update(overrides)

    def render(value):
        if isinstance(value, list):
            return "[" + ", ".join(f'"{v}"' for v in value) + "]"
        if isinstance(value, int):
            return str(value)
        return f'"{value}"'

    body = "\n".join(f"{k}: {render(v)}" for k, v in fields.items())
    path = directory / f"{ticket_id}_test.md"
    path.write_text(
        f"---\n{body}\npm-task: true\n---\n\n### Objective\n\nTest.\n", encoding="utf-8"
    )
    return path


@pytest.fixture
def ledger_dir(tmp_path):
    directory = tmp_path / "_ledger"
    directory.mkdir()
    return directory


# --- parsing ---------------------------------------------------------------


def test_frontmatter_survives_a_colon_inside_a_quoted_title(ledger_dir):
    """The blueprint's naive split mangled these."""
    write_ticket(ledger_dir, "T-001", title="Terrain: base elevation, q=0.05")
    assert ledger.load_tickets(ledger_dir)["T-001"].title == "Terrain: base elevation, q=0.05"


def test_fallback_parser_handles_the_schema_without_pyyaml():
    block = (
        'id: T-001\ntitle: "A: B"\ndependencies: ["T-002", "T-003"]\nprogress: 40\npm-task: true'
    )
    parsed = ledger._parse_frontmatter_fallback(block)
    assert parsed["title"] == "A: B"
    assert parsed["dependencies"] == ["T-002", "T-003"]
    assert parsed["progress"] == 40
    assert parsed["pm-task"] is True


def test_files_beginning_with_underscore_are_not_tickets(ledger_dir):
    write_ticket(ledger_dir, "T-001")
    (ledger_dir / "_INDEX.md").write_text("---\nid: T-999\n---\n", encoding="utf-8")
    assert set(ledger.load_tickets(ledger_dir)) == {"T-001"}


def test_a_malformed_id_is_ignored_rather_than_crashing(ledger_dir):
    write_ticket(ledger_dir, "T-001")
    write_ticket(ledger_dir, "bad-id")
    assert set(ledger.load_tickets(ledger_dir)) == {"T-001"}


# --- DAG -------------------------------------------------------------------


def test_a_dependency_cycle_is_detected(ledger_dir):
    write_ticket(ledger_dir, "T-001", dependencies=["T-002"], blocks=["T-002"])
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"], blocks=["T-001"])
    assert ledger.detect_cycles(ledger.load_tickets(ledger_dir))


def test_a_longer_cycle_is_detected(ledger_dir):
    write_ticket(ledger_dir, "T-001", dependencies=["T-003"])
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"])
    write_ticket(ledger_dir, "T-003", dependencies=["T-002"])
    assert ledger.detect_cycles(ledger.load_tickets(ledger_dir))


def test_an_acyclic_graph_reports_no_cycles(ledger_dir):
    write_ticket(ledger_dir, "T-001", blocks=["T-002"])
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"])
    assert ledger.detect_cycles(ledger.load_tickets(ledger_dir)) == []


def test_a_dangling_dependency_does_not_crash_cycle_detection(ledger_dir):
    """Blueprint regression: it built a 7-argument Ticket for an 8-field dataclass."""
    write_ticket(ledger_dir, "T-001", dependencies=["T-404"])
    assert ledger.detect_cycles(ledger.load_tickets(ledger_dir)) == []


def test_a_dangling_dependency_is_still_reported_by_the_schema_check(ledger_dir):
    write_ticket(ledger_dir, "T-001", dependencies=["T-404"])
    problems = ledger.validate_schema(ledger.load_tickets(ledger_dir))
    assert any("T-404 does not exist" in p for p in problems)


# --- reciprocity -----------------------------------------------------------


def test_a_one_sided_edge_is_reported(ledger_dir):
    """Blueprint regression: the rule was stated but never checked."""
    write_ticket(ledger_dir, "T-001")  # does not declare blocks
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"])
    missing = ledger.check_reciprocity(ledger.load_tickets(ledger_dir))
    assert ("T-001", "T-002", "blocks") in missing


def test_a_reciprocal_edge_passes(ledger_dir):
    write_ticket(ledger_dir, "T-001", blocks=["T-002"])
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"])
    assert ledger.check_reciprocity(ledger.load_tickets(ledger_dir)) == []


def test_fix_repairs_a_one_sided_edge_in_place(ledger_dir, tmp_path, capsys):
    write_ticket(ledger_dir, "T-001")
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"])
    assert ledger.main(["--root", str(tmp_path), "lint", "--fix"]) == 0
    assert ledger.load_tickets(ledger_dir)["T-001"].blocks == ["T-002"]


# --- ready queue -----------------------------------------------------------


def test_priority_sorts_by_rank_not_alphabetically(ledger_dir):
    """Blueprint regression: string sorting put 'critical' below 'high'."""
    for i, priority in enumerate(("low", "critical", "medium", "high"), start=1):
        write_ticket(ledger_dir, f"T-00{i}", priority=priority)
    order = [t.priority for t in ledger.ready_tickets(ledger.load_tickets(ledger_dir))]
    assert order == ["critical", "high", "medium", "low"]


def test_a_ticket_with_an_open_dependency_is_not_ready(ledger_dir):
    write_ticket(ledger_dir, "T-001", blocks=["T-002"])
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"])
    assert [t.id for t in ledger.ready_tickets(ledger.load_tickets(ledger_dir))] == ["T-001"]


def test_closing_a_dependency_unblocks_its_dependent(ledger_dir):
    write_ticket(
        ledger_dir, "T-001", status="done", progress=100, completed="2026-01-01", blocks=["T-002"]
    )
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"])
    assert [t.id for t in ledger.ready_tickets(ledger.load_tickets(ledger_dir))] == ["T-002"]


def test_a_cancelled_dependency_also_unblocks(ledger_dir):
    write_ticket(ledger_dir, "T-001", status="cancelled", blocks=["T-002"])
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"])
    assert [t.id for t in ledger.ready_tickets(ledger.load_tickets(ledger_dir))] == ["T-002"]


# --- schema ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"status": "started"}, "status"),
        ({"priority": "urgent"}, "priority"),
        ({"progress": 150}, "progress"),
        ({"status": "done", "progress": 100}, "completed date is empty"),
        ({"status": "done", "completed": "2026-01-01"}, "progress is 0"),
    ],
)
def test_schema_violations_are_reported(ledger_dir, overrides, expected):
    write_ticket(ledger_dir, "T-001", **overrides)
    problems = ledger.validate_schema(ledger.load_tickets(ledger_dir))
    assert any(expected in p for p in problems)


def test_a_missing_required_field_is_reported(ledger_dir):
    (ledger_dir / "T-001_x.md").write_text(
        '---\nid: T-001\ntitle: "x"\nstatus: todo\n---\n', encoding="utf-8"
    )
    problems = ledger.validate_schema(ledger.load_tickets(ledger_dir))
    assert any("missing required fields" in p for p in problems)


# --- commands --------------------------------------------------------------


def test_lint_exits_non_zero_on_a_broken_graph(ledger_dir, tmp_path):
    write_ticket(ledger_dir, "T-001", dependencies=["T-002"], blocks=["T-002"])
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"], blocks=["T-001"])
    assert ledger.main(["--root", str(tmp_path), "lint"]) == 1


def test_json_output_is_machine_readable(ledger_dir, tmp_path, capsys):
    write_ticket(ledger_dir, "T-001")
    ledger.main(["--root", str(tmp_path), "ready", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["n_ready"] == 1
    assert payload["tickets"][0]["id"] == "T-001"


def test_new_scaffolds_a_ticket_that_passes_the_schema_check(tmp_path, capsys):
    (tmp_path / "_ledger").mkdir()
    assert ledger.main(["--root", str(tmp_path), "new", "T-042", "A new thing"]) == 0
    created = list((tmp_path / "_ledger").glob("T-042_*.md"))
    assert len(created) == 1
    assert ledger.validate_schema(ledger.load_tickets(tmp_path / "_ledger")) == []


def test_new_rejects_a_malformed_id(tmp_path):
    (tmp_path / "_ledger").mkdir()
    assert ledger.main(["--root", str(tmp_path), "new", "nope", "x"]) == 1


def test_chain_reports_an_unknown_name(ledger_dir, tmp_path):
    write_ticket(ledger_dir, "T-001")
    assert ledger.main(["--root", str(tmp_path), "chain", "no-such-chain"]) == 1


def test_canvas_lays_out_dependencies_left_to_right(ledger_dir, tmp_path, capsys):
    write_ticket(ledger_dir, "T-001", blocks=["T-002"])
    write_ticket(ledger_dir, "T-002", dependencies=["T-001"], blocks=["T-003"])
    write_ticket(ledger_dir, "T-003", dependencies=["T-002"])
    assert ledger.main(["--root", str(tmp_path), "canvas"]) == 0

    canvas = json.loads((tmp_path / "_WORKFLOW.canvas").read_text())
    positions = {n["id"]: n["x"] for n in canvas["nodes"]}
    assert positions["T-001"] < positions["T-002"] < positions["T-003"]
    assert {(e["fromNode"], e["toNode"]) for e in canvas["edges"]} == {
        ("T-001", "T-002"),
        ("T-002", "T-003"),
    }


# --- NOTES budget ----------------------------------------------------------


def test_notes_within_budget_passes(tmp_path):
    (tmp_path / "NOTES.md").write_text("line\n" * 100, encoding="utf-8")
    assert ledger.cmd_notes_check(tmp_path / "NOTES.md") == 0


def test_notes_over_budget_fails(tmp_path):
    (tmp_path / "NOTES.md").write_text("line\n" * 201, encoding="utf-8")
    assert ledger.cmd_notes_check(tmp_path / "NOTES.md") == 1


def test_a_missing_notes_file_fails(tmp_path):
    assert ledger.cmd_notes_check(tmp_path / "NOTES.md") == 1


# --- the real ledger -------------------------------------------------------


def test_the_projects_own_ledger_is_valid():
    root = Path(__file__).resolve().parents[1]
    tickets = ledger.load_tickets(root / "_ledger")
    assert len(tickets) > 0
    assert ledger.validate_schema(tickets) == []
    assert ledger.detect_cycles(tickets) == []
    assert ledger.check_reciprocity(tickets) == []


def test_every_work_chain_has_a_context_bundle():
    root = Path(__file__).resolve().parents[1]
    chains = {t.work_chain for t in ledger.load_tickets(root / "_ledger").values()}
    missing = [c for c in chains if not (root / "context_bundles" / f"{c}.json").exists()]
    assert missing == []


def test_every_bundle_points_at_files_that_exist():
    root = Path(__file__).resolve().parents[1]
    missing = []
    for bundle_path in (root / "context_bundles").glob("*.json"):
        bundle = json.loads(bundle_path.read_text())
        for key in ("source_files", "test_files", "reference_docs"):
            missing += [f"{bundle_path.name}: {f}" for f in bundle[key] if not (root / f).exists()]
    assert missing == []


def test_the_projects_notes_file_is_within_budget():
    root = Path(__file__).resolve().parents[1]
    assert len((root / "NOTES.md").read_text().splitlines()) <= ledger.NOTES_MAX_LINES


def test_a_done_ticket_cannot_depend_on_an_open_one(ledger_dir):
    """Reopening a ticket has to visibly reopen everything downstream of it.

    Without this, a result can keep its "done" badge after the evidence it rests on
    has been withdrawn, which is precisely how a retracted finding stays published.
    """
    write_ticket(ledger_dir, "T-001", blocks=["T-002"])  # open
    write_ticket(
        ledger_dir,
        "T-002",
        dependencies=["T-001"],
        status="done",
        progress=100,
        completed="2026-01-01",
    )
    problems = ledger.validate_schema(ledger.load_tickets(ledger_dir))
    assert any("depends on open T-001" in p for p in problems)


def test_a_done_ticket_on_closed_dependencies_passes(ledger_dir):
    write_ticket(
        ledger_dir, "T-001", blocks=["T-002"], status="done", progress=100, completed="2026-01-01"
    )
    write_ticket(
        ledger_dir,
        "T-002",
        dependencies=["T-001"],
        status="done",
        progress=100,
        completed="2026-01-02",
    )
    assert ledger.validate_schema(ledger.load_tickets(ledger_dir)) == []


def test_a_cancelled_dependency_still_counts_as_closed(ledger_dir):
    write_ticket(ledger_dir, "T-001", blocks=["T-002"], status="cancelled")
    write_ticket(
        ledger_dir,
        "T-002",
        dependencies=["T-001"],
        status="done",
        progress=100,
        completed="2026-01-01",
    )
    assert ledger.validate_schema(ledger.load_tickets(ledger_dir)) == []
