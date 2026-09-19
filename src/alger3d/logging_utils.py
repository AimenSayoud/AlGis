"""Phase logging and run metadata.

Every notebook opens with a logger and writes a run-metadata record, so that any
output file can be traced back to the exact commit and package versions that made it.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import platform
import subprocess
import sys
from importlib import metadata
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover
    from alger3d.config import Config

__all__ = ["get_logger", "git_commit", "package_versions", "write_run_metadata"]

_LOG_FORMAT = "%(asctime)s %(levelname)-7s [%(name)s] %(message)s"
_DATE_FORMAT = "%H:%M:%S"

#: Packages whose versions materially affect numeric results and are therefore recorded.
TRACKED_PACKAGES = (
    "alger3d",
    "numpy",
    "pandas",
    "geopandas",
    "shapely",
    "pyproj",
    "rasterio",
    "rioxarray",
    "xarray",
    "statsmodels",
    "scikit-learn",
    "exactextract",
    "gdal",
)


def get_logger(phase: str, level: int = logging.INFO) -> logging.Logger:
    """Return a logger named after the phase, e.g. ``alger3d.p5``.

    Repeated calls for the same phase reuse the handler, so running a notebook cell
    twice does not duplicate every log line.
    """
    logger = logging.getLogger(f"alger3d.{phase}")
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler(stream=sys.stdout)
        handler.setFormatter(logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT))
        logger.addHandler(handler)
    logger.propagate = False
    return logger


def git_commit(root: Path) -> str:
    """Return the current commit SHA, suffixed ``-dirty`` when the tree has changes.

    Returns ``"unknown"`` if *root* is not a git work tree or git is unavailable —
    a missing SHA must not stop a run, only be recorded as missing.
    """
    try:
        sha = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        ).stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return "unknown"
    return f"{sha}-dirty" if dirty else sha


def package_versions(packages: tuple[str, ...] = TRACKED_PACKAGES) -> dict[str, str]:
    """Return ``{package: version}``, with ``"not installed"`` for absent packages."""
    out: dict[str, str] = {}
    for name in packages:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = "not installed"
    return out


def write_run_metadata(cfg: Config, phase: str, extra: dict[str, Any] | None = None) -> Path:
    """Record who ran what, when, with which code, into ``reports/runs/``.

    Args:
        cfg: Loaded project configuration.
        phase: Phase identifier, e.g. ``"p5"``.
        extra: Additional key/value pairs to store alongside the standard record.

    Returns:
        Path of the JSON file written.
    """
    now = dt.datetime.now(dt.UTC)
    record: dict[str, Any] = {
        "phase": phase,
        "timestamp_utc": now.isoformat(timespec="seconds"),
        "git_commit": git_commit(cfg.root),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "config_source": str(cfg.source.relative_to(cfg.root)),
        "work_crs": cfg.work_crs,
        "seed": cfg.seed,
        "packages": package_versions(),
    }
    if extra:
        record["extra"] = extra

    out = cfg.path("runs", f"{phase}_{now.strftime('%Y%m%dT%H%M%S')}.json")
    out.write_text(json.dumps(record, indent=2, sort_keys=True), encoding="utf-8")
    get_logger(phase).info("run metadata → %s", out.relative_to(cfg.root))
    return out
