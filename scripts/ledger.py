#!/usr/bin/env python3
"""ALGER-3D ticket and state CLI.

Implements ``docs/plan/04_TICKET_AND_NOTES_SYSTEM.md``: atomic markdown tickets in
``_ledger/``, a dependency DAG that is linted rather than trusted, work chains with
context bundles, and a hard line budget on ``NOTES.md``.

Standard library only, so it runs in CI and in pre-commit without the analysis
environment. PyYAML is used for frontmatter when available and a strict fallback
parser otherwise.

Commands::

    ledger.py lint [--fix]     schema, DAG acyclicity, dependency reciprocity
    ledger.py ready            unblocked tickets, highest priority first
    ledger.py chain <name>     a work chain and its just-in-time context bundle
    ledger.py stats            counts by status, discipline and milestone
    ledger.py new <id> <title> scaffold a ticket with the full schema
    ledger.py canvas           regenerate _WORKFLOW.canvas from the DAG
    ledger.py notes-check      fail if NOTES.md exceeds its line budget

Every command accepts ``--json`` for machine consumption.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ID_PATTERN = re.compile(r"^[A-Z]-\d{3}$")
NOTES_MAX_LINES = 200

STATUSES = ("todo", "in-progress", "review", "done", "cancelled")
PRIORITIES = ("low", "medium", "high", "critical")
CLOSED_STATUSES = ("done", "cancelled")

#: Explicit rank, because sorting priority strings alphabetically puts "critical"
#: below "high" and "low" above "medium" — the bug in the original blueprint.
PRIORITY_RANK = {name: i for i, name in enumerate(PRIORITIES)}

DISCIPLINE_COLOURS = {
    "terrain": "5",
    "vector": "4",
    "height": "2",
    "viz": "6",
    "paper": "1",
    "insar": "3",
    "data": "4",
    "infra": "6",
}

REQUIRED_FIELDS = (
    "id",
    "title",
    "status",
    "priority",
    "progress",
    "assignee",
    "discipline",
    "work_chain",
    "milestone",
    "dependencies",
    "blocks",
)


@dataclass
class Ticket:
    """One atomic unit of work."""

    id: str
    title: str
    status: str = "todo"
    priority: str = "medium"
    progress: int = 0
    assignee: str = "unassigned"
    discipline: str = "general"
    work_chain: str = "default"
    milestone: str = ""
    dependencies: list[str] = field(default_factory=list)
    blocks: list[str] = field(default_factory=list)
    completed: str = ""
    sha: str = ""
    path: Path = field(default_factory=Path)

    @property
    def is_closed(self) -> bool:
        """True when the ticket no longer blocks anything downstream."""
        return self.status in CLOSED_STATUSES

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["path"] = str(self.path)
        return data


# ---------------------------------------------------------------------------
# Frontmatter parsing
# ---------------------------------------------------------------------------


def parse_frontmatter(text: str) -> dict[str, Any]:
    """Extract the YAML frontmatter block from a markdown file.

    Uses PyYAML when it is importable. The fallback parser handles the subset the
    schema uses — quoted strings (including ones containing colons), inline lists,
    integers and booleans — rather than the naive split that mangled them in the
    original blueprint.
    """
    match = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.DOTALL)
    if not match:
        return {}
    block = match.group(1)

    try:
        import yaml

        data = yaml.safe_load(block)
        return data if isinstance(data, dict) else {}
    except ImportError:
        return _parse_frontmatter_fallback(block)


def _parse_frontmatter_fallback(block: str) -> dict[str, Any]:
    """Minimal YAML subset parser for environments without PyYAML."""
    data: dict[str, Any] = {}
    for raw in block.splitlines():
        line = raw.split("  #")[0].rstrip()
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if not key:
            continue
        data[key] = _parse_scalar(value)
    return data


def _parse_scalar(value: str) -> Any:
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [item.strip().strip("\"'") for item in inner.split(",") if item.strip()]
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    if value.lower() in ("true", "false"):
        return value.lower() == "true"
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    return value


# ---------------------------------------------------------------------------
# Loading and validation
# ---------------------------------------------------------------------------


def load_tickets(ledger_dir: Path) -> dict[str, Ticket]:
    """Read every ticket in *ledger_dir*. Files starting with ``_`` are not tickets."""
    tickets: dict[str, Ticket] = {}
    if not ledger_dir.is_dir():
        return tickets

    for path in sorted(ledger_dir.glob("*.md")):
        if path.name.startswith("_"):
            continue
        meta = parse_frontmatter(path.read_text(encoding="utf-8"))
        ticket_id = str(meta.get("id", "")).strip()
        if not ID_PATTERN.match(ticket_id):
            continue
        tickets[ticket_id] = Ticket(
            id=ticket_id,
            title=str(meta.get("title", path.stem)),
            status=str(meta.get("status", "todo")),
            priority=str(meta.get("priority", "medium")),
            progress=int(meta.get("progress", 0) or 0),
            assignee=str(meta.get("assignee", "unassigned")),
            discipline=str(meta.get("discipline", "general")),
            work_chain=str(meta.get("work_chain", "default")),
            milestone=str(meta.get("milestone", "")),
            dependencies=_as_list(meta.get("dependencies")),
            blocks=_as_list(meta.get("blocks")),
            completed=str(meta.get("completed", "") or ""),
            sha=str(meta.get("sha", "") or ""),
            path=path,
        )
    return tickets


def _as_list(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


def validate_schema(tickets: dict[str, Ticket]) -> list[str]:
    """Return one message per schema violation."""
    problems: list[str] = []
    for ticket in tickets.values():
        where = ticket.path.name
        if ticket.status not in STATUSES:
            problems.append(f"{where}: status {ticket.status!r} not in {STATUSES}")
        if ticket.priority not in PRIORITIES:
            problems.append(f"{where}: priority {ticket.priority!r} not in {PRIORITIES}")
        if not 0 <= ticket.progress <= 100:
            problems.append(f"{where}: progress {ticket.progress} outside 0-100")
        if ticket.status == "done" and not ticket.completed:
            problems.append(f"{where}: status is done but completed date is empty")
        if ticket.status == "done" and ticket.progress != 100:
            problems.append(f"{where}: status is done but progress is {ticket.progress}")
        for dep in ticket.dependencies:
            if dep not in tickets:
                problems.append(f"{where}: dependency {dep} does not exist")
        for blocked in ticket.blocks:
            if blocked not in tickets:
                problems.append(f"{where}: blocks {blocked}, which does not exist")
        # A closed ticket resting on an open one is a claim that cannot be true:
        # either the dependency was not really needed, or the work is not really
        # done. Reopening a ticket must visibly reopen everything downstream of it.
        if ticket.is_closed:
            open_deps = [
                d for d in ticket.dependencies if d in tickets and not tickets[d].is_closed
            ]
            if open_deps:
                problems.append(
                    f"{where}: status is {ticket.status} but depends on open "
                    f"{', '.join(sorted(open_deps))}"
                )
        meta = parse_frontmatter(ticket.path.read_text(encoding="utf-8"))
        missing = [f for f in REQUIRED_FIELDS if f not in meta]
        if missing:
            problems.append(f"{where}: missing required fields {missing}")
    return problems


def detect_cycles(tickets: dict[str, Ticket]) -> list[list[str]]:
    """Return every dependency cycle, as lists of ticket ids.

    Depth-first search with an explicit recursion stack. Unlike the blueprint, a
    dangling dependency is simply skipped rather than constructing a placeholder
    ticket — that construction raised ``TypeError`` on the very input it was meant
    to tolerate.
    """
    visited: set[str] = set()
    on_stack: list[str] = []
    on_stack_set: set[str] = set()
    cycles: list[list[str]] = []

    def visit(node: str) -> None:
        visited.add(node)
        on_stack.append(node)
        on_stack_set.add(node)
        ticket = tickets.get(node)
        for dep in ticket.dependencies if ticket else []:
            if dep not in tickets:
                continue
            if dep in on_stack_set:
                cycles.append(on_stack[on_stack.index(dep) :] + [dep])
            elif dep not in visited:
                visit(dep)
        on_stack.pop()
        on_stack_set.discard(node)

    for ticket_id in sorted(tickets):
        if ticket_id not in visited:
            visit(ticket_id)
    return cycles


def check_reciprocity(tickets: dict[str, Ticket]) -> list[tuple[str, str, str]]:
    """Find declared edges that are missing their mirror.

    If ``T-004`` depends on ``T-002`` then ``T-002`` must declare that it blocks
    ``T-004``. The blueprint describes this rule but never checks it.

    Returns:
        ``(ticket_id, other_id, missing_field)`` triples, where *missing_field* is
        the field that must gain *other_id* on *ticket_id*.
    """
    missing: list[tuple[str, str, str]] = []
    for ticket in tickets.values():
        for dep in ticket.dependencies:
            other = tickets.get(dep)
            if other is not None and ticket.id not in other.blocks:
                missing.append((other.id, ticket.id, "blocks"))
        for blocked in ticket.blocks:
            other = tickets.get(blocked)
            if other is not None and ticket.id not in other.dependencies:
                missing.append((other.id, ticket.id, "dependencies"))
    return sorted(set(missing))


def ready_tickets(tickets: dict[str, Ticket]) -> list[Ticket]:
    """Open tickets whose dependencies are all closed, highest priority first."""
    ready = [
        t
        for t in tickets.values()
        if t.status == "todo" and all(tickets[d].is_closed for d in t.dependencies if d in tickets)
    ]
    return sorted(ready, key=lambda t: (-PRIORITY_RANK.get(t.priority, 0), t.id))


def topological_rank(tickets: dict[str, Ticket]) -> dict[str, int]:
    """Longest-path depth of each ticket in the dependency DAG.

    Used to lay out the canvas left to right. Tickets in a cycle get rank 0, since
    the lint step fails on cycles anyway.
    """
    rank: dict[str, int] = {}

    def depth(node: str, seen: frozenset[str]) -> int:
        if node in rank:
            return rank[node]
        if node in seen:
            return 0
        ticket = tickets.get(node)
        deps = [d for d in (ticket.dependencies if ticket else []) if d in tickets]
        value = 0 if not deps else 1 + max(depth(d, seen | {node}) for d in deps)
        rank[node] = value
        return value

    for ticket_id in tickets:
        depth(ticket_id, frozenset())
    return rank


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def _emit(payload: dict[str, Any], as_json: bool, text: str) -> None:
    print(json.dumps(payload, indent=2) if as_json else text)


def cmd_lint(tickets: dict[str, Ticket], root: Path, fix: bool, as_json: bool) -> int:
    schema_problems = validate_schema(tickets)
    cycles = detect_cycles(tickets)
    reciprocity = check_reciprocity(tickets)

    if fix and reciprocity:
        fixed = _fix_reciprocity(tickets, reciprocity)
        tickets = load_tickets(root / "_ledger")
        reciprocity = check_reciprocity(tickets)
        print(f"[FIX] repaired {fixed} reciprocal edge(s)")

    problems = list(schema_problems)
    problems += [f"dependency cycle: {' -> '.join(c)}" for c in cycles]
    problems += [
        f"{tid}: must declare {other} in {field_name} (declared on the other side only)"
        for tid, other, field_name in reciprocity
    ]

    payload = {
        "n_tickets": len(tickets),
        "ok": not problems,
        "schema_problems": schema_problems,
        "cycles": cycles,
        "reciprocity": [list(r) for r in reciprocity],
    }
    if problems:
        text = "\n".join([f"[FAIL] {p}" for p in problems])
        _emit(payload, as_json, text)
        if not as_json:
            print(f"\n{len(problems)} problem(s) in {len(tickets)} ticket(s)", file=sys.stderr)
        return 1

    _emit(
        payload,
        as_json,
        f"[OK] {len(tickets)} tickets: schema valid, DAG acyclic, edges reciprocal.",
    )
    return 0


def _fix_reciprocity(tickets: dict[str, Ticket], missing: list[tuple[str, str, str]]) -> int:
    """Add the missing half of each declared edge, in place."""
    by_ticket: dict[str, list[tuple[str, str]]] = {}
    for ticket_id, other, field_name in missing:
        by_ticket.setdefault(ticket_id, []).append((other, field_name))

    fixed = 0
    for ticket_id, edges in by_ticket.items():
        ticket = tickets[ticket_id]
        text = ticket.path.read_text(encoding="utf-8")
        for other, field_name in edges:
            current = sorted(set(getattr(ticket, field_name) + [other]))
            rendered = "[" + ", ".join(f'"{v}"' for v in current) + "]"
            pattern = re.compile(rf"^{field_name}:.*$", re.MULTILINE)
            if pattern.search(text):
                text = pattern.sub(f"{field_name}: {rendered}", text, count=1)
                setattr(ticket, field_name, current)
                fixed += 1
        ticket.path.write_text(text, encoding="utf-8")
    return fixed


def cmd_ready(tickets: dict[str, Ticket], as_json: bool) -> int:
    ready = ready_tickets(tickets)
    payload = {"n_ready": len(ready), "tickets": [t.to_dict() for t in ready]}
    lines = [
        f"\n{'ID':<8} {'PRIORITY':<10} {'DISCIPLINE':<12} {'ASSIGNEE':<14} TITLE",
        "-" * 92,
    ]
    lines += [
        f"{t.id:<8} {t.priority:<10} {t.discipline:<12} {t.assignee:<14} {t.title}" for t in ready
    ]
    blocked = sum(
        1
        for t in tickets.values()
        if t.status == "todo"
        and any(not tickets[d].is_closed for d in t.dependencies if d in tickets)
    )
    lines.append(f"\n{len(ready)} ready, {blocked} blocked, {len(tickets)} total\n")
    _emit(payload, as_json, "\n".join(lines))
    return 0


def cmd_chain(tickets: dict[str, Ticket], name: str, root: Path, as_json: bool) -> int:
    chain = sorted((t for t in tickets.values() if t.work_chain == name), key=lambda t: t.id)
    if not chain:
        chains = sorted({t.work_chain for t in tickets.values()})
        print(
            f"[FAIL] no tickets in work chain {name!r}. Known chains: {', '.join(chains)}",
            file=sys.stderr,
        )
        return 1

    bundle_path = root / "context_bundles" / f"{name}.json"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8")) if bundle_path.exists() else {}
    ready_ids = {t.id for t in ready_tickets(tickets)}

    marks = {"done": "[x]", "in-progress": "[~]", "review": "[?]", "cancelled": "[-]"}
    lines = [
        "=" * 78,
        f"  Work chain: {name}  ({len(chain)} tickets)",
        "=" * 78,
    ]
    for t in chain:
        mark = marks.get(t.status, "[ ]")
        flag = (
            " READY"
            if t.id in ready_ids
            else ("" if t.is_closed else f" blocked by {', '.join(t.dependencies)}")
        )
        lines.append(f"  {mark} {t.id}  {t.title}  (@{t.assignee}){flag}")

    if bundle:
        lines.append("\n  Load just these files:")
        lines += [f"    - {f}" for f in bundle.get("source_files", [])]
        lines += [f"    - {f}" for f in bundle.get("test_files", [])]
        lines += [f"    - {f}" for f in bundle.get("reference_docs", [])]
        tests = bundle.get("test_files", [])
        if tests:
            lines.append(f"\n  Test command:  pytest {' '.join(tests)}")
        if bundle.get("estimated_tokens"):
            lines.append(f"  Estimated context: ~{bundle['estimated_tokens']} tokens")
        if bundle.get("parallel_safe_with"):
            lines.append(f"  Parallel-safe with: {', '.join(bundle['parallel_safe_with'])}")
    else:
        lines.append(f"\n  No context bundle at {bundle_path.relative_to(root)}")
    lines.append("=" * 78 + "\n")

    payload = {"chain": name, "tickets": [t.to_dict() for t in chain], "bundle": bundle}
    _emit(payload, as_json, "\n".join(lines))
    return 0


def cmd_stats(tickets: dict[str, Ticket], as_json: bool) -> int:
    def tally(attr: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for t in tickets.values():
            counts[getattr(t, attr)] = counts.get(getattr(t, attr), 0) + 1
        return dict(sorted(counts.items()))

    closed = sum(1 for t in tickets.values() if t.is_closed)
    payload = {
        "total": len(tickets),
        "closed": closed,
        "by_status": tally("status"),
        "by_discipline": tally("discipline"),
        "by_milestone": tally("milestone"),
        "by_work_chain": tally("work_chain"),
    }
    share = closed / len(tickets) if tickets else 0.0
    lines = [f"\n{len(tickets)} tickets, {closed} closed ({share:.0%})"]
    for label in ("by_status", "by_milestone", "by_discipline", "by_work_chain"):
        lines.append(f"\n  {label.replace('by_', '').replace('_', ' ')}:")
        lines += [f"    {k or '(unset)':<26} {v}" for k, v in payload[label].items()]
    _emit(payload, as_json, "\n".join(lines) + "\n")
    return 0


TICKET_TEMPLATE = """---
id: {id}
title: "{title}"
status: todo
priority: medium
progress: 0
assignee: "unassigned"
discipline: "{discipline}"
work_chain: "{work_chain}"
milestone: "{milestone}"
dependencies: []
blocks: []
completed: ""
sha: ""
pm-task: true
---

### Objective

One paragraph stating the precise deliverable and why it exists. Someone reading this
in three weeks must know what "done" looks like without opening another file.

### Acceptance Criteria

- [ ] ...
- [ ] Unit test added and passing.
- [ ] `make check` green.
"""


def cmd_new(
    root: Path, ticket_id: str, title: str, discipline: str, chain: str, milestone: str
) -> int:
    if not ID_PATTERN.match(ticket_id):
        print(
            f"[FAIL] {ticket_id!r} must be an uppercase letter, a dash and three digits, e.g. T-001",
            file=sys.stderr,
        )
        return 1
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48]
    path = root / "_ledger" / f"{ticket_id}_{slug}.md"
    if path.exists():
        print(f"[FAIL] {path.name} already exists", file=sys.stderr)
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        TICKET_TEMPLATE.format(
            id=ticket_id,
            title=title,
            discipline=discipline,
            work_chain=chain,
            milestone=milestone,
        ),
        encoding="utf-8",
    )
    print(f"[OK] created {path.relative_to(root)}")
    return 0


def cmd_canvas(tickets: dict[str, Ticket], root: Path) -> int:
    """Write ``_WORKFLOW.canvas``: an Obsidian Canvas of the dependency DAG."""
    ranks = topological_rank(tickets)
    column_width, row_height, node_w, node_h = 420, 130, 320, 90

    per_column: dict[int, int] = {}
    nodes, edges = [], []
    for ticket_id in sorted(tickets, key=lambda t: (ranks.get(t, 0), t)):
        ticket = tickets[ticket_id]
        col = ranks.get(ticket_id, 0)
        row = per_column.get(col, 0)
        per_column[col] = row + 1
        nodes.append(
            {
                "id": ticket_id,
                "type": "text",
                "text": f"**{ticket.id}** · {ticket.status}\n{ticket.title}\n@{ticket.assignee}",
                "x": col * column_width,
                "y": row * row_height,
                "width": node_w,
                "height": node_h,
                "color": DISCIPLINE_COLOURS.get(ticket.discipline, "6"),
            }
        )
        for dep in ticket.dependencies:
            if dep in tickets:
                edges.append(
                    {
                        "id": f"{dep}->{ticket_id}",
                        "fromNode": dep,
                        "fromSide": "right",
                        "toNode": ticket_id,
                        "toSide": "left",
                    }
                )

    out = root / "_WORKFLOW.canvas"
    out.write_text(json.dumps({"nodes": nodes, "edges": edges}, indent=2), encoding="utf-8")
    print(f"[OK] wrote {out.name}: {len(nodes)} nodes, {len(edges)} edges")
    return 0


def cmd_notes_check(notes_path: Path, max_lines: int = NOTES_MAX_LINES) -> int:
    if not notes_path.exists():
        print(f"[FAIL] {notes_path.name} does not exist", file=sys.stderr)
        return 1
    lines = len(notes_path.read_text(encoding="utf-8").splitlines())
    if lines > max_lines:
        print(
            f"[FAIL] {notes_path.name} is {lines} lines (limit {max_lines}). "
            "Move the oldest session block to docs/archive/notes_archive.md.",
            file=sys.stderr,
        )
        return 1
    headroom = max_lines - lines
    warning = "  (approaching the limit — archive soon)" if headroom < 20 else ""
    print(f"[OK] {notes_path.name} is {lines}/{max_lines} lines.{warning}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    # Common flags live on a parent parser so they work on either side of the
    # subcommand: `ledger.py --json ready` and `ledger.py ready --json` both do.
    # SUPPRESS is what makes this work: without it, a subparser's default would
    # overwrite a value the user gave before the subcommand, silently ignoring it.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--root", default=argparse.SUPPRESS, help="project root (default: current directory)"
    )
    common.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="machine-readable output",
    )

    parser = argparse.ArgumentParser(
        prog="ledger.py", description="ALGER-3D ticket and state CLI", parents=[common]
    )
    sub = parser.add_subparsers(dest="command", required=True)

    lint = sub.add_parser(
        "lint", parents=[common], help="verify schema, DAG acyclicity and edge reciprocity"
    )
    lint.add_argument("--fix", action="store_true", help="add missing reciprocal edges in place")

    sub.add_parser("ready", parents=[common], help="list unblocked tickets, highest priority first")

    chain = sub.add_parser("chain", parents=[common], help="show a work chain and its bundle")
    chain.add_argument("name")

    sub.add_parser("stats", parents=[common], help="counts by status, milestone and discipline")

    new = sub.add_parser("new", parents=[common], help="scaffold a ticket")
    new.add_argument("id")
    new.add_argument("title")
    new.add_argument("--discipline", default="general")
    new.add_argument("--chain", default="default")
    new.add_argument("--milestone", default="")

    sub.add_parser("canvas", parents=[common], help="regenerate _WORKFLOW.canvas from the DAG")
    notes = sub.add_parser(
        "notes-check", parents=[common], help="fail if NOTES.md exceeds its line budget"
    )
    notes.add_argument("--max-lines", type=int, default=NOTES_MAX_LINES)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(getattr(args, "root", ".")).resolve()
    as_json = getattr(args, "json", False)

    if args.command == "new":
        return cmd_new(root, args.id, args.title, args.discipline, args.chain, args.milestone)
    if args.command == "notes-check":
        return cmd_notes_check(root / "NOTES.md", args.max_lines)

    tickets = load_tickets(root / "_ledger")
    if args.command == "lint":
        return cmd_lint(tickets, root, args.fix, as_json)
    if args.command == "ready":
        return cmd_ready(tickets, as_json)
    if args.command == "chain":
        return cmd_chain(tickets, args.name, root, as_json)
    if args.command == "stats":
        return cmd_stats(tickets, as_json)
    if args.command == "canvas":
        return cmd_canvas(tickets, root)
    return 1


if __name__ == "__main__":
    sys.exit(main())
