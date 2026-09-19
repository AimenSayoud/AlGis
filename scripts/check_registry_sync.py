#!/usr/bin/env python3
"""Enforce principle 9: no hand-typed numbers in any report.

Two checks, both of which fail the build:

1. **Template purity.** ``templates/report.md.j2`` may not contain a bare decimal number
   outside a Jinja expression or comment. A number in the template is a number nobody
   recomputed, and it will be wrong the first time a parameter changes.
2. **Report freshness.** If ``reports/final_report.md`` exists, re-rendering the template
   against the current registry must reproduce it byte for byte. Otherwise the committed
   report and the registry disagree, and the reader cannot tell which is right.

Missing registry keys render as a visible ``«missing: key»`` marker rather than an
exception, so an early-phase report shows exactly which numbers do not exist yet.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

TEMPLATE_RELPATH = Path("templates") / "report.md.j2"
REPORT_RELPATH = Path("reports") / "final_report.md"

#: Reported everywhere, so it lives in one place rather than being typed per sentence.
CONFIDENCE_LEVEL = "95 %"

DISTRICTS = ["bab_el_oued", "casbah", "telemly"]
SOURCES = ["h_ob25d", "h_gba", "h_glo_nd", "h_osm", "h_ens"]

#: A decimal with a fractional part, or a number carrying a unit — the shapes a
#: hand-typed result takes. Bare integers are allowed: they appear in prose, headings
#: and Jinja loop bounds far more often than as smuggled results.
BARE_NUMBER = re.compile(r"(?<![\w.])\d+\.\d+(?![\w.])|(?<![\w.])\d+\s*(?:m|km|mm/yr|%)(?![\w])")

#: Regions of the template where numbers are legitimate: Jinja expressions, statements,
#: comments, fenced code blocks, and Markdown table separator rows.
_STRIPPERS = (
    re.compile(r"\{\{.*?\}\}", re.DOTALL),
    re.compile(r"\{%.*?%\}", re.DOTALL),
    re.compile(r"\{#.*?#\}", re.DOTALL),
    re.compile(r"```.*?```", re.DOTALL),
    re.compile(r"`[^`\n]*`"),
)


def find_bare_numbers(text: str) -> list[tuple[int, str]]:
    """Return ``(line number, offending text)`` for every bare number in *text*."""
    masked = text
    for pattern in _STRIPPERS:
        masked = pattern.sub(lambda m: re.sub(r"\S", " ", m.group(0)), masked)

    offenders = []
    for lineno, line in enumerate(masked.splitlines(), start=1):
        if set(line.strip()) <= set("|-: "):  # Markdown table separator
            continue
        offenders += [(lineno, match.group(0)) for match in BARE_NUMBER.finditer(line)]
    return offenders


def render(root: Path, registry: dict) -> str:
    """Render the report template against *registry*."""
    from jinja2 import Environment, FileSystemLoader, StrictUndefined

    def reg(key: str):
        entry = registry.get(key)
        return f"«missing: {key}»" if entry is None else entry["value"]

    def ci(key: str) -> str:
        value, lo, hi = reg(key), reg(f"{key}_ci_lo"), reg(f"{key}_ci_hi")
        n = reg(key.rsplit(".", 1)[0] + ".n")
        return f"{value} m ({CONFIDENCE_LEVEL} CI {lo}–{hi}, n = {n})"

    env = Environment(
        loader=FileSystemLoader(str(root / "templates")),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )
    template = env.get_template(TEMPLATE_RELPATH.name)
    return template.render(
        reg=reg,
        ci=ci,
        districts=DISTRICTS,
        confidence_level=CONFIDENCE_LEVEL,
        sources=SOURCES,
        registry_path=str(REPORT_RELPATH),
        generated_utc=dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        git_commit="see reports/runs/",
    )


def _load_registry(root: Path) -> dict:
    import json

    path = root / "data" / "03_outputs" / "registry" / "metrics_registry.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _strip_volatile(text: str) -> str:
    """Drop the generation timestamp, which changes on every render by design."""
    return re.sub(r"^> Generated from .*$", "", text, flags=re.MULTILINE)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument(
        "--write", action="store_true", help="render the report instead of checking it"
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    template_path = root / TEMPLATE_RELPATH
    if not template_path.exists():
        print(f"[FAIL] {TEMPLATE_RELPATH} not found", file=sys.stderr)
        return 1

    offenders = find_bare_numbers(template_path.read_text(encoding="utf-8"))
    if offenders:
        for lineno, text in offenders:
            print(
                f"[FAIL] {TEMPLATE_RELPATH}:{lineno}: hand-typed number {text!r}. "
                "Write it to the metrics registry and reference it with {{ reg(...) }}.",
                file=sys.stderr,
            )
        return 1

    registry = _load_registry(root)
    rendered = render(root, registry)

    report_path = root / REPORT_RELPATH
    if args.write:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(rendered, encoding="utf-8")
        missing = rendered.count("«missing:")
        note = f" ({missing} registry key(s) still missing)" if missing else ""
        print(f"[OK] wrote {REPORT_RELPATH}{note}")
        return 0

    if report_path.exists():
        committed = report_path.read_text(encoding="utf-8")
        if _strip_volatile(committed) != _strip_volatile(rendered):
            print(
                f"[FAIL] {REPORT_RELPATH} does not match the registry. "
                "Run `make report` and commit the result.",
                file=sys.stderr,
            )
            return 1

    keys = len(registry)
    print(f"[OK] report template contains no hand-typed numbers; registry holds {keys} key(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
