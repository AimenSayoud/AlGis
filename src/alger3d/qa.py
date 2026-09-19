"""Quality assertions.

Every phase ends with a QA cell. These helpers make failures loud and specific: a run
that produces wrong numbers quietly is far worse than one that stops with a message.

:class:`QAReport` collects named checks so a notebook can run them all, print a summary
and then fail once, rather than stopping at the first problem and hiding the rest.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    import geopandas as gpd
    import pandas as pd

__all__ = [
    "QACheck",
    "QAError",
    "QAReport",
    "assert_finite_share",
    "assert_no_missing",
    "assert_range",
    "assert_unique",
    "assert_valid_geometry",
]


class QAError(AssertionError):
    """Raised when a quality assertion fails."""


def assert_unique(values: Any, name: str = "id") -> None:
    """Fail unless every value is distinct.

    Raises:
        QAError: listing up to five offending values.
    """
    import pandas as pd

    series = pd.Series(list(values))
    duplicated = series[series.duplicated()].unique()
    if len(duplicated):
        sample = ", ".join(map(str, duplicated[:5]))
        raise QAError(f"{name} is not unique: {len(duplicated)} duplicates, e.g. {sample}")


def assert_range(
    values: Any, lo: float, hi: float, name: str = "value", allow_nan: bool = True
) -> None:
    """Fail unless all finite values lie within ``[lo, hi]``.

    Args:
        values: Array-like of numbers.
        lo: Inclusive lower bound.
        hi: Inclusive upper bound.
        name: Label used in the error message.
        allow_nan: When False, NaN is itself a failure.

    Raises:
        QAError: reporting how many values are out of range and the observed extremes.
    """
    arr = np.asarray(values, dtype=float)
    nan_count = int(np.isnan(arr).sum())
    if nan_count and not allow_nan:
        raise QAError(f"{name} contains {nan_count} NaN values and allow_nan is False")
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        return
    bad = int(((finite < lo) | (finite > hi)).sum())
    if bad:
        raise QAError(
            f"{name}: {bad}/{finite.size} values outside [{lo}, {hi}] "
            f"(observed {finite.min():.3f} … {finite.max():.3f})"
        )


def assert_finite_share(values: Any, min_share: float, name: str = "value") -> float:
    """Fail unless at least *min_share* of the values are finite.

    Returns:
        The observed finite share, for logging or the registry.

    Raises:
        QAError: if the share falls below *min_share*.
    """
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        raise QAError(f"{name}: no values at all")
    share = float(np.isfinite(arr).mean())
    if share < min_share:
        raise QAError(f"{name}: only {share:.1%} finite, need at least {min_share:.1%}")
    return share


def assert_no_missing(df: pd.DataFrame, columns: list[str], name: str = "table") -> None:
    """Fail if any of *columns* is absent from the frame or contains nulls."""
    missing_cols = [c for c in columns if c not in df.columns]
    if missing_cols:
        raise QAError(f"{name} is missing columns {missing_cols}")
    counts = {c: int(df[c].isna().sum()) for c in columns}
    offenders = {c: n for c, n in counts.items() if n}
    if offenders:
        raise QAError(f"{name} has nulls in required columns: {offenders}")


def assert_valid_geometry(gdf: gpd.GeoDataFrame, name: str = "geometry") -> None:
    """Fail on empty, null or invalid geometries.

    Raises:
        QAError: counting each category; run ``shapely.make_valid`` before this check.
    """
    null = int(gdf.geometry.isna().sum())
    empty = int(gdf.geometry.is_empty.sum())
    invalid = int((~gdf.geometry.is_valid).sum())
    if null or empty or invalid:
        raise QAError(
            f"{name}: {null} null, {empty} empty, {invalid} invalid geometries — "
            "apply make_valid and drop empties first"
        )


@dataclass
class QACheck:
    """One named check and its outcome."""

    name: str
    passed: bool
    message: str = ""


@dataclass
class QAReport:
    """Collect several checks, then fail once with the full picture.

    Example::

        qa = QAReport("p4")
        qa.check("z_base finite", lambda: assert_finite_share(df.z_base, 1.0, "z_base"))
        qa.check("base below centroid", lambda: assert_range(df.z_base - df.z_ground_centroid, -50, 0.5))
        qa.raise_if_failed()
    """

    phase: str
    checks: list[QACheck] = field(default_factory=list)

    def check(self, name: str, fn) -> bool:
        """Run *fn*, recording whether it raised. Returns True if it passed."""
        try:
            fn()
        except (QAError, AssertionError, ValueError) as exc:
            self.checks.append(QACheck(name, passed=False, message=str(exc)))
            return False
        self.checks.append(QACheck(name, passed=True))
        return True

    @property
    def failures(self) -> list[QACheck]:
        """Checks that did not pass."""
        return [c for c in self.checks if not c.passed]

    @property
    def passed(self) -> bool:
        """True if every check passed."""
        return not self.failures

    def summary(self) -> str:
        """Human-readable one-line-per-check summary."""
        lines = [
            f"QA {self.phase}: {len(self.checks) - len(self.failures)}/{len(self.checks)} passed"
        ]
        for c in self.checks:
            mark = "PASS" if c.passed else "FAIL"
            lines.append(f"  [{mark}] {c.name}" + (f" — {c.message}" if c.message else ""))
        return "\n".join(lines)

    def raise_if_failed(self) -> None:
        """Raise :class:`QAError` with the full summary if any check failed."""
        if self.failures:
            raise QAError(self.summary())
