#!/usr/bin/env python3
"""Pre-commit guard: keep data, secrets and notebooks out of the repository.

``.gitignore`` already covers the normal cases. This catches the ones that slip past it:
a `git add -f`, a new data extension nobody thought to ignore, a `.env` copied to an
unusual name, or a licence-restricted VHR file. It receives staged paths from pre-commit.
"""

from __future__ import annotations

import sys
from pathlib import Path

#: Committed deliberately: provenance, the frozen AOI, the reference sample, the registry.
ALLOWED = (
    "data/manifest.csv",
    "data/00_raw/aoi/",
    "data/00_raw/reference/",
    "data/03_outputs/registry/",
)

DATA_SUFFIXES = {
    ".tif",
    ".tiff",
    ".parquet",
    ".geoparquet",
    ".nc",
    ".h5",
    ".hdf5",
    ".zip",
    ".gpkg",
    ".shp",
    ".dbf",
    ".shx",
    ".sbn",
    ".laz",
    ".las",
    ".pmtiles",
    ".mbtiles",
    ".safe",
    ".img",
    ".jp2",
    ".npy",
    ".npz",
}
SECRET_NAMES = {".env", ".netrc", "credentials.json", "secrets.yaml", "secrets.yml"}


def problems_for(path_str: str) -> list[str]:
    path = Path(path_str)
    posix = path.as_posix()
    found = []

    if path.name in SECRET_NAMES or (path.suffix == ".env" and path.name != "secrets.example.env"):
        found.append(f"{posix}: looks like a credentials file")

    if posix.startswith("data/00_raw/vhr/") and path.suffix.lower() != ".txt":
        found.append(f"{posix}: licence-restricted VHR imagery must never be committed")

    if (
        posix.startswith("data/")
        and path.name != ".gitkeep"
        and not any(posix.startswith(a) for a in ALLOWED)
    ):
        found.append(
            f"{posix}: data/ is git-ignored except the manifest, AOI, reference and registry"
        )

    if path.suffix.lower() in DATA_SUFFIXES and not any(posix.startswith(a) for a in ALLOWED):
        found.append(f"{posix}: {path.suffix} is a data file; keep it in git-ignored data/")

    if posix.startswith("notebooks/") and path.suffix == ".ipynb":
        found.append(f"{posix}: commit the jupytext .py source, not the executed notebook")

    return found


def main(argv: list[str]) -> int:
    found = [problem for path in argv for problem in problems_for(path)]
    if found:
        print("[FAIL] refusing to commit:", file=sys.stderr)
        for problem in found:
            print(f"  - {problem}", file=sys.stderr)
        print(
            "\nIf this is genuinely intended, add an explicit exception to .gitignore "
            "and to ALLOWED in scripts/check_no_data_committed.py.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
