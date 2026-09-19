"""Data manifest — provenance for every raw file.

``data/00_raw/`` is immutable and git-ignored. The manifest is the committed record of
what was downloaded, from where, under which licence, and with which checksum. A raw
file with no manifest row does not exist as far as the pipeline is concerned.

Google Earth is deliberately absent from every code path here: it is visual QA only and
must never become a data source (ADR-0003).
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from alger3d.config import Config

__all__ = ["FIELDS", "ManifestError", "ManifestRow", "read", "register", "sha256", "verify"]

FIELDS = (
    "path",
    "source",
    "url",
    "version",
    "licence",
    "licence_class",
    "retrieved_utc",
    "sha256",
    "bytes",
    "notes",
)

#: Sources that may never be recorded, because their terms forbid derived data.
FORBIDDEN_SOURCES = ("google earth", "google maps", "google satellite")


class ManifestError(RuntimeError):
    """Raised on a forbidden source, a missing file or a checksum mismatch."""


@dataclass(frozen=True)
class ManifestRow:
    """One raw file's provenance record."""

    path: str
    source: str
    url: str
    version: str
    licence: str
    licence_class: str
    retrieved_utc: str
    sha256: str
    bytes: int
    notes: str


def sha256(p: Path, chunk: int = 1 << 20) -> str:
    """Return the SHA-256 hex digest of a file, read in 1 MiB chunks."""
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def _manifest_path(cfg: Config) -> Path:
    p = cfg.root / cfg.get("paths.manifest")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def register(
    cfg: Config,
    path: str | Path,
    source: str,
    url: str,
    licence: str,
    licence_class: str,
    version: str = "",
    notes: str = "",
) -> ManifestRow:
    """Append a provenance row for a downloaded file.

    Re-registering the same path replaces its row, so a re-download updates provenance
    instead of accumulating duplicates.

    Args:
        cfg: Loaded configuration.
        path: File that was downloaded; must exist and live inside the project root.
        source: Human-readable source name, e.g. ``"Copernicus DEM GLO-30"``.
        url: Where it came from — a URL, an S3 key, a STAC item id or a CLI invocation.
        licence: Licence text or identifier, e.g. ``"CC-BY-NC-SA-4.0"``.
        licence_class: One of ``open``, ``noncommercial``, ``restricted``.
        version: Release, tile or year identifier.
        notes: Anything a future reader needs, e.g. resampling applied on download.

    Returns:
        The row that was written.

    Raises:
        ManifestError: if the source is forbidden, or the file is missing or outside
            the project root.
    """
    from alger3d.config import LICENCE_CLASSES

    if any(bad in source.lower() for bad in FORBIDDEN_SOURCES):
        raise ManifestError(
            f"{source!r} may not be registered as data: Google imagery is visual QA only "
            "(see docs/decisions/0003-remote-only-principle.md)"
        )
    if licence_class not in LICENCE_CLASSES:
        raise ManifestError(
            f"licence_class must be one of {LICENCE_CLASSES}, got {licence_class!r}"
        )

    p = Path(path).resolve()
    if not p.exists():
        raise ManifestError(f"cannot register a file that does not exist: {p}")
    try:
        rel = p.relative_to(cfg.root)
    except ValueError as exc:
        raise ManifestError(f"{p} is outside the project root {cfg.root}") from exc

    row = ManifestRow(
        path=str(rel),
        source=source,
        url=url,
        version=version,
        licence=licence,
        licence_class=licence_class,
        retrieved_utc=dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        sha256=sha256(p),
        bytes=p.stat().st_size,
        notes=notes,
    )

    rows = {r.path: r for r in read(cfg)}
    rows[row.path] = row
    _write_all(cfg, list(rows.values()))
    return row


def _write_all(cfg: Config, rows: list[ManifestRow]) -> None:
    mf = _manifest_path(cfg)
    with mf.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(FIELDS))
        writer.writeheader()
        for row in sorted(rows, key=lambda r: r.path):
            writer.writerow(asdict(row))


def read(cfg: Config) -> list[ManifestRow]:
    """Return every manifest row, or an empty list if the manifest does not exist."""
    mf = _manifest_path(cfg)
    if not mf.exists():
        return []
    with mf.open(newline="", encoding="utf-8") as f:
        out = []
        for raw in csv.DictReader(f):
            record = {k: raw.get(k, "") or "" for k in FIELDS}
            record["bytes"] = int(record["bytes"] or 0)
            out.append(ManifestRow(**record))
        return out


def verify(cfg: Config, strict: bool = False) -> dict[str, list[str]]:
    """Re-check every manifest row against the files on disk.

    Args:
        cfg: Loaded configuration.
        strict: Raise instead of reporting when anything is wrong.

    Returns:
        ``{"missing": [...], "changed": [...], "ok": [...]}`` with manifest-relative paths.

    Raises:
        ManifestError: if *strict* and any file is missing or its checksum changed.
    """
    result: dict[str, list[str]] = {"missing": [], "changed": [], "ok": []}
    for row in read(cfg):
        p = cfg.root / row.path
        if not p.exists():
            result["missing"].append(row.path)
        elif sha256(p) != row.sha256:
            result["changed"].append(row.path)
        else:
            result["ok"].append(row.path)
    if strict and (result["missing"] or result["changed"]):
        raise ManifestError(
            f"manifest out of sync: {len(result['missing'])} missing, "
            f"{len(result['changed'])} changed — raw data is immutable, re-download instead"
        )
    return result
