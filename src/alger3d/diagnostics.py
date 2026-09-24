"""RQ1 — modelling *why* global height products fail.

The expected finding is that global products degrade in the Casbah. That on its own is
an anecdote. The contribution is explaining the degradation as a function of measurable
urban form: terrain slope, canyon ratio, footprint compactness, party walls, size and
merged-block status.

Two models per source, because they answer different questions:

* a linear model of the **signed** error, with heteroskedasticity-robust standard
  errors, showing which conditions bias a product high or low;
* a median regression of the **absolute** error, showing which conditions make it
  imprecise regardless of sign. Median regression is used rather than OLS because
  absolute errors in the medina are heavily right-skewed.

Sample size dictates ambition: with only the street-level reference (n ≈ 60) at most
three or four predictors are admissible and univariate relationships carry the argument.
With a dense VHR reference (n in the hundreds) the full model plus a cross-validated
random forest with permutation importance becomes defensible.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    import pandas as pd

__all__ = [
    "DEFAULT_PREDICTORS",
    "ErrorModel",
    "error_model",
    "max_predictors_for",
    "partial_dependence",
    "univariate_effects",
]

#: Candidate RQ1 predictors, all computed from open vectors and the DEM.
DEFAULT_PREDICTORS = (
    "slope_deg",
    "ground_range",
    "log_area",
    "compactness",
    "shared_wall_ratio",
    "hw_ratio",
    "flag_merged_block",
)

#: Rule of thumb: at least this many observations per fitted predictor.
OBS_PER_PREDICTOR = 15


def max_predictors_for(n: int, obs_per_predictor: int = OBS_PER_PREDICTOR) -> int:
    """How many predictors *n* observations can support, at least one."""
    return max(1, int(n // obs_per_predictor))


@dataclass
class ErrorModel:
    """Fitted error models for one height source.

    Attributes:
        source: Height column that was modelled.
        n: Observations used after dropping missing predictors.
        predictors: Predictors actually fitted.
        bias_model: OLS of signed error with HC3 robust covariance, or None if the fit
            was not attempted.
        abs_model: Median (quantile) regression of absolute error, or None.
        note: Why the model was reduced or skipped, if it was.
    """

    source: str
    n: int
    predictors: tuple[str, ...]
    bias_model: Any = None
    abs_model: Any = None
    note: str = ""

    def summary_frame(self) -> pd.DataFrame:
        """Coefficients, robust standard errors and 95 % intervals of the bias model."""
        import pandas as pd

        if self.bias_model is None:
            return pd.DataFrame(columns=["term", "coef", "std_err", "ci_lo", "ci_hi", "p_value"])
        ci = self.bias_model.conf_int()
        return pd.DataFrame(
            {
                "term": self.bias_model.params.index,
                "coef": self.bias_model.params.to_numpy(),
                "std_err": self.bias_model.bse.to_numpy(),
                "ci_lo": ci[0].to_numpy(),
                "ci_hi": ci[1].to_numpy(),
                "p_value": self.bias_model.pvalues.to_numpy(),
            }
        )


def _prepare(df: pd.DataFrame, source: str, ref_col: str, predictors: tuple[str, ...]):
    """Build the modelling frame: error, absolute error and available predictors."""
    import pandas as pd

    work = df.copy()
    if "log_area" in predictors and "log_area" not in work.columns:
        if "area_m2" not in work.columns:
            raise KeyError("log_area requested but area_m2 is not in the table")
        work["log_area"] = np.log(work["area_m2"].to_numpy(dtype=float))

    available = tuple(p for p in predictors if p in work.columns)
    work["err"] = work[source].to_numpy(dtype=float) - work[ref_col].to_numpy(dtype=float)
    work["abserr"] = work["err"].abs()

    keep = ["err", "abserr", *available]
    work = work[keep].replace([np.inf, -np.inf], np.nan).dropna()
    for p in available:
        if work[p].dtype == bool:
            work[p] = work[p].astype(float)
    # A constant predictor carries no information and makes the design singular.
    constant = [p for p in available if work[p].nunique() <= 1]
    if constant:
        work = work.drop(columns=constant)
        available = tuple(p for p in available if p not in constant)
    return pd.DataFrame(work), available


def error_model(
    df: pd.DataFrame,
    source: str,
    ref_col: str = "h_ref",
    predictors: tuple[str, ...] = DEFAULT_PREDICTORS,
    obs_per_predictor: int = OBS_PER_PREDICTOR,
) -> ErrorModel:
    """Fit the signed-bias and absolute-error models for one height source.

    The predictor set is truncated to what the sample supports, in the declared order
    of *predictors*, rather than overfitting a small reference and reporting confident
    nonsense. The truncation is recorded in :attr:`ErrorModel.note`.

    Args:
        df: Table with the source height, the reference height and the predictors.
        source: Column holding the modelled height, e.g. ``"h_ob25d"``.
        ref_col: Column holding the reference height.
        predictors: Candidate predictors, most important first.
        obs_per_predictor: Observations required per fitted predictor.

    Returns:
        An :class:`ErrorModel`; ``bias_model`` and ``abs_model`` are None when there
        were too few observations to fit anything.
    """
    import statsmodels.formula.api as smf

    work, available = _prepare(df, source, ref_col, predictors)
    n = len(work)
    if n < 2 * obs_per_predictor:
        return ErrorModel(
            source=source,
            n=n,
            predictors=(),
            note=f"only {n} complete observations; report univariate effects instead",
        )

    budget = max_predictors_for(n, obs_per_predictor)
    used = available[:budget]
    note = ""
    if len(used) < len(available):
        note = (
            f"predictors truncated to {len(used)} of {len(available)} "
            f"for n={n} at {obs_per_predictor} observations per predictor"
        )

    formula_rhs = " + ".join(used)
    bias = smf.ols(f"err ~ {formula_rhs}", data=work).fit(cov_type="HC3")
    try:
        abs_model = smf.quantreg(f"abserr ~ {formula_rhs}", data=work).fit(q=0.5)
    except (ValueError, np.linalg.LinAlgError) as exc:  # pragma: no cover - singular design
        abs_model = None
        note = f"{note}; median regression failed: {exc}".strip("; ")

    return ErrorModel(
        source=source, n=n, predictors=used, bias_model=bias, abs_model=abs_model, note=note
    )


def univariate_effects(
    df: pd.DataFrame,
    source: str,
    ref_col: str = "h_ref",
    predictors: tuple[str, ...] = DEFAULT_PREDICTORS,
) -> pd.DataFrame:
    """One simple regression of signed error per predictor.

    This is the honest fallback when the reference sample is small: a set of clearly
    reported univariate relationships with intervals, rather than one multivariate
    model that the data cannot support.

    Returns:
        A frame with ``predictor``, ``n``, ``slope``, ``std_err``, ``ci_lo``,
        ``ci_hi``, ``p_value`` and Spearman ``rho``.
    """
    import pandas as pd
    import statsmodels.formula.api as smf
    from scipy import stats

    work, available = _prepare(df, source, ref_col, predictors)
    rows = []
    for p in available:
        sub = work[["err", p]].dropna()
        if len(sub) < 5 or sub[p].nunique() <= 1:
            continue
        fit = smf.ols(f"err ~ {p}", data=sub).fit(cov_type="HC3")
        ci = fit.conf_int().loc[p]
        rho, p_rho = stats.spearmanr(sub[p], sub["err"])
        rows.append(
            {
                "predictor": p,
                "n": len(sub),
                "slope": float(fit.params[p]),
                "std_err": float(fit.bse[p]),
                "ci_lo": float(ci[0]),
                "ci_hi": float(ci[1]),
                "p_value": float(fit.pvalues[p]),
                "spearman_rho": float(rho),
                "spearman_p": float(p_rho),
            }
        )
    return pd.DataFrame(rows)


def partial_dependence(
    model: ErrorModel, df: pd.DataFrame, predictor: str, n_points: int = 40
) -> pd.DataFrame:
    """Predicted signed error as one predictor varies, others held at their median.

    Args:
        model: A fitted :class:`ErrorModel`.
        df: The table the model was fitted on.
        predictor: Predictor to sweep.
        n_points: Number of points across its 5th-95th percentile range.

    Returns:
        A frame with the predictor's values and the predicted error, in metres.

    Raises:
        ValueError: if the model was not fitted, or does not include *predictor*.
    """
    import pandas as pd

    if model.bias_model is None:
        raise ValueError(f"no fitted bias model for {model.source}")
    if predictor not in model.predictors:
        raise ValueError(f"{predictor!r} is not among the fitted predictors {model.predictors}")

    work, _ = _prepare(df, model.source, "h_ref", model.predictors)
    grid = pd.DataFrame(
        {p: np.repeat(np.median(work[p].to_numpy(dtype=float)), n_points) for p in model.predictors}
    )
    lo, hi = np.quantile(work[predictor].to_numpy(dtype=float), [0.05, 0.95])
    grid[predictor] = np.linspace(lo, hi, n_points)
    grid["predicted_error"] = model.bias_model.predict(grid)
    return grid[[predictor, "predicted_error"]]
