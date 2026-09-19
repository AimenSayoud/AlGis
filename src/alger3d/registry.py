"""The metrics registry — the only place a reported number may come from.

Principle 9 of the project plan: *no hand-typed numbers*. Every value that appears in
a report, a table or the paper is written here by the notebook that computed it, and
read back by the Jinja2 report template. ``scripts/check_registry_sync.py`` fails the
build if the template contains a bare decimal.

Keys are dotted and describe *phase → stratum → source → statistic*::

    p6.casbah.h_ens.mae
    p6.casbah.h_ens.mae_ci_lo
    p1.icesat2.n_granules
"""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import math
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover
    import pandas as pd

    from alger3d.config import Config

__all__ = ["RegistryError", "get", "keys", "load", "path", "put", "put_table", "to_frame"]

#: Registry keys are dotted, lowercase, and contain no whitespace.
KEY_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_]*(\.[a-z0-9_][a-z0-9_]*)+$")


class RegistryError(RuntimeError):
    """Raised on an invalid key or an unserialisable value."""


def path(cfg: Config) -> Path:
    """Return the registry file path, creating its directory."""
    p = cfg.root / cfg.get("paths.registry")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def load(cfg: Config) -> dict[str, Any]:
    """Return the whole registry, or an empty dict if it does not exist yet."""
    p = path(cfg)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RegistryError(f"{p} is not valid JSON: {exc}") from exc


def _coerce(value: Any) -> Any:
    """Convert numpy scalars and non-finite floats into JSON-safe values."""
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        with contextlib.suppress(AttributeError, ValueError):
            value = value.item()
    if isinstance(value, float):
        if math.isnan(value):
            return None
        if math.isinf(value):
            raise RegistryError("refusing to store an infinite value in the registry")
    if isinstance(value, dict):
        return {str(k): _coerce(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_coerce(v) for v in value]
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    if isinstance(value, float):
        return value
    raise RegistryError(f"cannot store {type(value).__name__} in the registry: {value!r}")


def _write(p: Path, registry: dict[str, Any]) -> None:
    """Write the registry atomically, so an interrupted run cannot truncate it."""
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(registry, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(p)


def put(cfg: Config, key: str, value: Any, phase: str, note: str = "") -> None:
    """Store *value* under a dotted *key*.

    Args:
        cfg: Loaded configuration.
        key: Dotted key, e.g. ``"p6.casbah.h_ens.mae"``.
        value: Scalar, list or plain mapping. NaN is stored as ``null``.
        phase: Phase that produced the value, e.g. ``"p6b"``.
        note: Free-text provenance, e.g. which split the value was computed on.

    Raises:
        RegistryError: on a malformed key or an unserialisable value.
    """
    if not KEY_PATTERN.match(key):
        raise RegistryError(
            f"invalid registry key {key!r}: use dotted lowercase segments, "
            "e.g. 'p6.casbah.h_ens.mae'"
        )
    registry = load(cfg)
    registry[key] = {
        "value": _coerce(value),
        "phase": phase,
        "note": note,
        "written_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
    }
    _write(path(cfg), registry)


def put_table(
    cfg: Config,
    df: pd.DataFrame,
    key_cols: list[str],
    value_cols: list[str],
    prefix: str,
    phase: str,
    ndigits: int = 2,
    note: str = "",
) -> int:
    """Write every cell of a results table to the registry.

    One key per (row, value column), named ``<prefix>.<key col values...>.<value col>``.
    Key-column values are slugified so that ``"Bab El Oued"`` becomes ``bab_el_oued``.

    Returns:
        The number of keys written.
    """
    registry = load(cfg)
    now = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    written = 0
    for _, row in df.iterrows():
        segments = [prefix, *[_slug(row[c]) for c in key_cols]]
        base = ".".join(segments)
        for col in value_cols:
            key = f"{base}.{_slug(col)}"
            if not KEY_PATTERN.match(key):
                raise RegistryError(f"table produced an invalid registry key {key!r}")
            value = row[col]
            if isinstance(value, float) or hasattr(value, "item"):
                value = _coerce(value)
                if isinstance(value, float):
                    value = round(value, ndigits)
            registry[key] = {
                "value": _coerce(value),
                "phase": phase,
                "note": note,
                "written_utc": now,
            }
            written += 1
    _write(path(cfg), registry)
    return written


def _slug(value: Any) -> str:
    """Normalise a label into a registry key segment."""
    text = str(value).strip().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


def get(cfg: Config, key: str, default: Any = None) -> Any:
    """Return the *value* stored under *key*, or *default* if it is absent."""
    entry = load(cfg).get(key)
    return default if entry is None else entry["value"]


def keys(cfg: Config, prefix: str = "") -> list[str]:
    """Return every registry key, optionally filtered by dotted *prefix*, sorted."""
    return sorted(k for k in load(cfg) if k.startswith(prefix))


def to_frame(cfg: Config, prefix: str = "") -> pd.DataFrame:
    """Return the registry as a tidy DataFrame with key, value, phase and note."""
    import pandas as pd

    registry = load(cfg)
    rows = [
        {"key": k, **{f: registry[k].get(f) for f in ("value", "phase", "note", "written_utc")}}
        for k in sorted(registry)
        if k.startswith(prefix)
    ]
    return pd.DataFrame(rows, columns=["key", "value", "phase", "note", "written_utc"])
