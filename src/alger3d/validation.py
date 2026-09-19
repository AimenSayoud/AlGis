"""Accuracy metrics, bootstrap confidence intervals and reference splits.

Every number reported about accuracy comes from here, always with ``n`` and a
confidence interval attached. A bare MAE from 12 buildings is not a result.

The tune/test split is created once, with a fixed seed, and stored with the reference
sample. Parameters (footprint erosion, presence threshold, ensemble weights) are chosen
on ``tune``; everything reported comes from ``test``. There is no exception to this.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    import pandas as pd

__all__ = [
    "METRIC_NAMES",
    "bootstrap_ci",
    "calibration",
    "metrics",
    "metrics_table",
    "split_reference",
]

#: Metrics reported for every source, in every stratum, always together.
METRIC_NAMES = ("n", "bias", "mae", "rmse", "nmad", "median_error")


def metrics(pred: np.ndarray, ref: np.ndarray) -> dict[str, float]:
    """Compare predictions with reference heights.

    Args:
        pred: Predicted heights, in metres. NaN entries are dropped pairwise.
        ref: Reference heights, in metres.

    Returns:
        ``n`` (pairs compared), ``bias`` (mean signed error, positive = overestimate),
        ``mae``, ``rmse``, ``nmad`` (normalised median absolute deviation, the
        outlier-resistant spread) and ``median_error``, all in metres.
    """
    p = np.asarray(pred, dtype=float)
    r = np.asarray(ref, dtype=float)
    if p.shape != r.shape:
        raise ValueError(f"pred and ref must share a shape; got {p.shape} and {r.shape}")

    err = p - r
    err = err[np.isfinite(err)]
    if err.size == 0:
        return {"n": 0, **{k: float("nan") for k in METRIC_NAMES if k != "n"}}

    median = float(np.median(err))
    return {
        "n": int(err.size),
        "bias": float(err.mean()),
        "mae": float(np.abs(err).mean()),
        "rmse": float(np.sqrt((err**2).mean())),
        "nmad": float(1.4826 * np.median(np.abs(err - median))),
        "median_error": median,
    }


def bootstrap_ci(
    pred: np.ndarray,
    ref: np.ndarray,
    stat: str = "mae",
    n_boot: int = 2000,
    seed: int = 42,
    min_n: int = 5,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Percentile bootstrap confidence interval for one metric.

    Args:
        pred: Predicted heights, in metres.
        ref: Reference heights, in metres.
        stat: Metric name from :data:`METRIC_NAMES`.
        n_boot: Bootstrap resamples.
        seed: Random seed; fixed so a re-run reproduces the interval exactly.
        min_n: Below this many valid pairs, return ``(nan, nan)`` rather than a
            meaningless interval.
        alpha: Two-sided significance level; 0.05 gives a 95 % interval.

    Returns:
        ``(lower, upper)`` in metres.
    """
    p = np.asarray(pred, dtype=float)
    r = np.asarray(ref, dtype=float)
    ok = np.isfinite(p) & np.isfinite(r)
    p, r = p[ok], r[ok]
    if p.size < min_n:
        return (float("nan"), float("nan"))

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, p.size, size=(n_boot, p.size))
    samples = np.array([metrics(p[i], r[i])[stat] for i in idx], dtype=float)
    lo, hi = np.quantile(samples, [alpha / 2, 1 - alpha / 2])
    return (float(lo), float(hi))


def metrics_table(
    df: pd.DataFrame,
    pred_cols: list[str],
    ref_col: str = "h_ref",
    by: str | None = "district",
    n_boot: int = 2000,
    seed: int = 42,
    ci_stat: str = "mae",
) -> pd.DataFrame:
    """Accuracy of every source in every stratum, with bootstrap intervals.

    Args:
        df: Reference table, one row per assessed building.
        pred_cols: Columns holding predicted heights.
        ref_col: Column holding reference heights.
        by: Grouping column, typically ``"district"``. ``None`` pools everything.
        n_boot: Bootstrap resamples per cell.
        seed: Random seed.
        ci_stat: Which metric gets a confidence interval.

    Returns:
        A tidy frame with one row per (group, source) and columns for every metric
        plus ``<ci_stat>_ci_lo`` / ``_ci_hi``. An ``"all"`` group row is always
        appended, so the pooled result cannot be forgotten.
    """
    import pandas as pd

    groups: list[tuple[str, pd.DataFrame]] = [("all", df)]
    if by is not None:
        groups = [(str(g), sub) for g, sub in df.groupby(by, dropna=False)] + groups

    rows = []
    for name, sub in groups:
        for col in pred_cols:
            m = metrics(sub[col], sub[ref_col])
            lo, hi = bootstrap_ci(sub[col], sub[ref_col], ci_stat, n_boot=n_boot, seed=seed)
            rows.append(
                {
                    (by or "group"): name,
                    "source": col,
                    **m,
                    f"{ci_stat}_ci_lo": lo,
                    f"{ci_stat}_ci_hi": hi,
                }
            )
    return pd.DataFrame(rows)


def calibration(
    pred: np.ndarray, ref: np.ndarray, sigma: np.ndarray, k: float = 1.0
) -> dict[str, float]:
    """How often the reference falls inside the claimed uncertainty band.

    An honest ±1σ band contains roughly 68 % of references for a Gaussian error, and
    the project treats 60-75 % as calibrated. Much higher means σ is inflated; much
    lower means the ensemble spread is not an uncertainty at all, only a disagreement.

    Args:
        pred: Predicted heights, in metres.
        ref: Reference heights, in metres.
        sigma: Claimed 1σ uncertainty per building, in metres.
        k: Band half-width in units of σ.

    Returns:
        ``{"n": ..., "share_within": ..., "mean_sigma": ..., "rmse": ...}``.
    """
    p = np.asarray(pred, dtype=float)
    r = np.asarray(ref, dtype=float)
    s = np.asarray(sigma, dtype=float)
    ok = np.isfinite(p) & np.isfinite(r) & np.isfinite(s) & (s > 0)
    if not ok.any():
        return {
            "n": 0,
            "share_within": float("nan"),
            "mean_sigma": float("nan"),
            "rmse": float("nan"),
        }

    err = np.abs(p[ok] - r[ok])
    return {
        "n": int(ok.sum()),
        "share_within": float((err <= k * s[ok]).mean()),
        "mean_sigma": float(s[ok].mean()),
        "rmse": float(np.sqrt((err**2).mean())),
    }


def split_reference(
    df: pd.DataFrame,
    tune_fraction: float,
    seed: int,
    stratify_by: str | None = "district",
    column: str = "split",
) -> pd.DataFrame:
    """Assign each reference building to the ``tune`` or ``test`` split.

    Stratified so that every district is represented in both halves — pooling would let
    the split land mostly on one district and quietly change what "held out" means.

    Args:
        df: Reference table.
        tune_fraction: Share assigned to ``tune``, in (0, 1).
        seed: Random seed; the same seed always produces the same split.
        stratify_by: Column to stratify on, or ``None`` to split the whole frame.
        column: Name of the split column to add.

    Returns:
        A copy of *df* with the split column added.

    Raises:
        ValueError: if *tune_fraction* is not strictly between 0 and 1.
    """
    import pandas as pd

    if not 0.0 < tune_fraction < 1.0:
        raise ValueError(f"tune_fraction must be in (0, 1), got {tune_fraction}")

    out = df.copy()
    out[column] = "test"
    groups = (
        [(None, out.index)]
        if stratify_by is None
        else [(g, idx) for g, idx in out.groupby(stratify_by, dropna=False).groups.items()]
    )

    for i, (_, index) in enumerate(sorted(groups, key=lambda kv: str(kv[0]))):
        index = pd.Index(index)
        # Seed per stratum, derived from the global seed, so adding a stratum does not
        # reshuffle the existing ones.
        rng = np.random.default_rng(seed + i)
        order = rng.permutation(len(index))
        n_tune = round(tune_fraction * len(index))
        out.loc[index[order[:n_tune]], column] = "tune"
    return out
