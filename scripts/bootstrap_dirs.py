#!/usr/bin/env python3
"""Recreate the git-ignored directory skeleton after a fresh clone.

Most data directories keep a committed ``.gitkeep``. ``data/00_raw/vhr/`` deliberately
does not: its ignore rule is absolute, because licence-restricted imagery must never
reach a commit even by accident. This recreates it, and any other directory a clone is
missing.
"""

from __future__ import annotations

import sys
from pathlib import Path

DIRECTORIES = [
    *[
        f"data/00_raw/{name}"
        for name in (
            "aoi",
            "overture",
            "gba",
            "google_25d",
            "glo30",
            "fabdem",
            "osm",
            "sentinel2",
            "icesat2",
            "sentinel1",
            "vhr",
            "reference",
        )
    ],
    "data/01_interim",
    "data/02_processed",
    *[f"data/03_outputs/{name}" for name in ("model", "web", "tables", "registry")],
    "reports/runs",
    *[f"reports/figures/p{n}" for n in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)],
]

VHR_NOTE = """Licence-restricted imagery only.

Raw very-high-resolution imagery delivered under an ESA Third Party Missions agreement
lives here and never leaves this directory. Only derived products (DSM, DTM, heights)
are published, and only in the `_research` variant.

This directory is ignored absolutely by .gitignore — no negation re-includes it.
"""


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    created = []
    for relative in DIRECTORIES:
        path = root / relative
        if not path.exists():
            path.mkdir(parents=True)
            created.append(relative)

    note = root / "data" / "00_raw" / "vhr" / "README.txt"
    if not note.exists():
        note.write_text(VHR_NOTE, encoding="utf-8")

    print(f"[OK] {len(DIRECTORIES)} directories present ({len(created)} created).")
    for relative in created:
        print(f"     + {relative}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
