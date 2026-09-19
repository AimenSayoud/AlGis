"""Figure helpers with one house style.

Every figure in the report is produced here so that colours, fonts and sizes are
consistent, and so that saving a figure always lands it in
``reports/figures/<phase>/`` at publication resolution.

A note on colour: height and error maps use perceptually uniform colormaps
(``viridis`` for magnitudes, ``RdBu_r`` for signed errors centred on zero). A signed
error shown on a sequential colormap invites the reader to see a gradient where the
meaningful boundary is the sign change.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    import pandas as pd
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure

    from alger3d.config import Config

__all__ = [
    "DISTRICT_COLOURS",
    "apply_style",
    "error_by_group",
    "error_vs_predictor",
    "save_figure",
    "scatter_pred_vs_ref",
]

#: Stable colours per stratum, so a district looks the same in every figure.
DISTRICT_COLOURS = {
    "bab_el_oued": "#1e88e5",
    "casbah": "#e53935",
    "telemly": "#43a047",
}

#: Sequential colormap for magnitudes; diverging, zero-centred for signed errors.
MAGNITUDE_CMAP = "viridis"
SIGNED_CMAP = "RdBu_r"

_STYLE = {
    "figure.dpi": 110,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "legend.frameon": False,
}


def apply_style() -> None:
    """Apply the project's matplotlib style. Call once per notebook."""
    import matplotlib as mpl

    mpl.rcParams.update(_STYLE)


def save_figure(fig: Figure, cfg: Config, phase: str, name: str) -> Path:
    """Save a figure under ``reports/figures/<phase>/<name>.png``.

    Args:
        fig: Figure to save.
        cfg: Loaded configuration.
        phase: Phase directory, e.g. ``"p6"``.
        name: File stem, without an extension.

    Returns:
        The path written.
    """
    out = cfg.figure_path(phase, f"{name}.png")
    fig.savefig(out)
    return out


def scatter_pred_vs_ref(
    df: pd.DataFrame,
    pred_col: str,
    ref_col: str = "h_ref",
    by: str | None = "district",
    ax: Axes | None = None,
    max_h: float | None = None,
) -> Axes:
    """Predicted against reference heights, with a 1:1 line.

    The 1:1 line is drawn rather than a regression line: the question is agreement with
    the reference, not correlation with it.
    """
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots(figsize=(4.2, 4.2))

    groups = [(None, df)] if by is None else list(df.groupby(by, dropna=False))
    for name, sub in groups:
        ax.scatter(
            sub[ref_col],
            sub[pred_col],
            s=16,
            alpha=0.75,
            label=str(name) if name is not None else None,
            color=DISTRICT_COLOURS.get(str(name)) if name is not None else None,
            edgecolor="none",
        )

    finite = np.concatenate([df[ref_col].to_numpy(dtype=float), df[pred_col].to_numpy(dtype=float)])
    finite = finite[np.isfinite(finite)]
    hi = max_h if max_h is not None else (finite.max() * 1.05 if finite.size else 1.0)
    ax.plot([0, hi], [0, hi], color="0.3", lw=1, ls="--", zorder=0)
    ax.set_xlim(0, hi)
    ax.set_ylim(0, hi)
    ax.set_xlabel(f"{ref_col} (m)")
    ax.set_ylabel(f"{pred_col} (m)")
    ax.set_aspect("equal")
    if by is not None:
        ax.legend(title=by, fontsize=8)
    return ax


def error_by_group(
    table: pd.DataFrame,
    group_col: str = "district",
    metric: str = "mae",
    ci_cols: tuple[str, str] = ("mae_ci_lo", "mae_ci_hi"),
    ax: Axes | None = None,
) -> Axes:
    """Dot-and-interval plot of one metric per source and stratum.

    Intervals are always shown. A point estimate without one invites a reader to
    compare two numbers that the sample size cannot distinguish.
    """
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots(figsize=(6.0, 0.45 * len(table) + 1.2))

    y = np.arange(len(table))[::-1]
    values = table[metric].to_numpy(dtype=float)
    has_ci = all(c in table.columns for c in ci_cols)
    if has_ci:
        lo = table[ci_cols[0]].to_numpy(dtype=float)
        hi = table[ci_cols[1]].to_numpy(dtype=float)
        ax.hlines(y, lo, hi, color="0.6", lw=2)

    colours = [DISTRICT_COLOURS.get(str(g), "#455a64") for g in table[group_col]]
    ax.scatter(values, y, color=colours, zorder=3, s=30)
    ax.set_yticks(y)
    ax.set_yticklabels([f"{r[group_col]} · {r['source']}" for _, r in table.iterrows()], fontsize=8)
    ax.set_xlabel(f"{metric} (m)")
    ax.set_xlim(left=0)
    return ax


def error_vs_predictor(
    df: pd.DataFrame,
    pred_col: str,
    predictor: str,
    ref_col: str = "h_ref",
    partial: pd.DataFrame | None = None,
    ax: Axes | None = None,
) -> Axes:
    """Signed error against one morphometric predictor — the RQ1 figure.

    Args:
        df: Reference table.
        pred_col: Modelled height column.
        predictor: Predictor on the x axis.
        ref_col: Reference height column.
        partial: Optional partial-dependence frame from
            :func:`alger3d.diagnostics.partial_dependence`, drawn as a line.
        ax: Existing axes to draw on.
    """
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots(figsize=(4.4, 3.2))

    err = df[pred_col].to_numpy(dtype=float) - df[ref_col].to_numpy(dtype=float)
    colours = [DISTRICT_COLOURS.get(str(d), "#455a64") for d in df.get("district", [""] * len(df))]
    ax.axhline(0, color="0.3", lw=1, ls="--", zorder=0)
    ax.scatter(df[predictor], err, s=16, c=colours, alpha=0.75, edgecolor="none")
    if partial is not None:
        ax.plot(partial[predictor], partial["predicted_error"], color="black", lw=1.6)
    ax.set_xlabel(predictor)
    ax.set_ylabel(f"{pred_col} − {ref_col} (m)")
    return ax
