"""RQ1 error models must recover an effect that was deliberately injected."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alger3d.diagnostics import (
    error_model,
    max_predictors_for,
    partial_dependence,
    univariate_effects,
)


def _synthetic(n=300, slope_effect=0.3, seed=3):
    rng = np.random.default_rng(seed)
    ref = rng.uniform(6, 30, n)
    slope = rng.uniform(0, 30, n)
    df = pd.DataFrame(
        {
            "h_ref": ref,
            "slope_deg": slope,
            "area_m2": rng.uniform(40, 800, n),
            "compactness": rng.uniform(0.3, 0.9, n),
            "shared_wall_ratio": rng.uniform(0, 1, n),
            "hw_ratio": rng.uniform(0.2, 4, n),
            "flag_merged_block": (rng.random(n) < 0.2).astype(float),
        }
    )
    df["h_x"] = ref + slope_effect * slope + rng.normal(0, 1.5, n)
    return df


def test_model_recovers_the_injected_slope_effect():
    model = error_model(_synthetic(slope_effect=0.3), "h_x")
    coefficients = model.summary_frame().set_index("term")
    assert coefficients.loc["slope_deg", "coef"] == pytest.approx(0.3, abs=0.05)


def test_the_injected_effect_is_significant_and_the_others_are_not():
    coefficients = error_model(_synthetic(), "h_x").summary_frame().set_index("term")
    assert coefficients.loc["slope_deg", "p_value"] < 0.001
    assert coefficients.loc["compactness", "p_value"] > 0.05


def test_confidence_interval_contains_the_truth_and_excludes_zero():
    coefficients = (
        error_model(_synthetic(slope_effect=0.3), "h_x").summary_frame().set_index("term")
    )
    lo, hi = coefficients.loc["slope_deg", ["ci_lo", "ci_hi"]]
    assert lo < 0.3 < hi
    assert lo > 0


def test_no_injected_effect_gives_a_coefficient_near_zero():
    coefficients = (
        error_model(_synthetic(slope_effect=0.0), "h_x").summary_frame().set_index("term")
    )
    lo, hi = coefficients.loc["slope_deg", ["ci_lo", "ci_hi"]]
    assert lo < 0 < hi


def test_predictor_count_is_capped_by_the_sample_size():
    assert max_predictors_for(60) == 4
    assert max_predictors_for(300) == 20
    assert max_predictors_for(3) == 1


def test_a_small_reference_sample_truncates_the_predictor_set():
    """n ≈ 60, as expected from the street-level reference alone."""
    model = error_model(_synthetic(n=60), "h_x")
    assert len(model.predictors) == 4
    assert "truncated" in model.note


def test_a_sample_too_small_to_model_is_refused_rather_than_fitted():
    model = error_model(_synthetic(n=20), "h_x")
    assert model.bias_model is None
    assert "univariate" in model.note
    assert model.summary_frame().empty


def test_univariate_effects_find_the_slope_relationship():
    effects = univariate_effects(_synthetic(), "h_x").set_index("predictor")
    assert effects.loc["slope_deg", "slope"] == pytest.approx(0.3, abs=0.05)
    assert effects.loc["slope_deg", "spearman_rho"] > 0.5


def test_log_area_is_derived_when_absent():
    model = error_model(_synthetic(), "h_x")
    assert "log_area" in model.predictors


def test_a_constant_predictor_is_dropped_instead_of_making_the_design_singular():
    df = _synthetic()
    df["compactness"] = 0.5
    model = error_model(df, "h_x")
    assert "compactness" not in model.predictors
    assert model.bias_model is not None


def test_partial_dependence_is_monotonic_in_the_injected_direction():
    df = _synthetic(slope_effect=0.3)
    model = error_model(df, "h_x")
    pd_frame = partial_dependence(model, df, "slope_deg", n_points=10)
    assert len(pd_frame) == 10
    assert np.all(np.diff(pd_frame["predicted_error"].to_numpy()) > 0)


def test_partial_dependence_rejects_a_predictor_that_was_not_fitted():
    df = _synthetic()
    model = error_model(df, "h_x")
    with pytest.raises(ValueError, match="not among the fitted"):
        partial_dependence(model, df, "w_gap")
