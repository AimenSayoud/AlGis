"""Accuracy metrics, bootstrap intervals and the tune/test split."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alger3d.validation import (
    bootstrap_ci,
    calibration,
    metrics,
    metrics_table,
    split_reference,
)


def test_metrics_match_values_computed_by_hand():
    pred = np.array([10.0, 12.0, 8.0])
    ref = np.array([9.0, 10.0, 9.0])  # errors: +1, +2, -1
    m = metrics(pred, ref)
    assert m["n"] == 3
    assert m["bias"] == pytest.approx(2 / 3)
    assert m["mae"] == pytest.approx(4 / 3)
    assert m["rmse"] == pytest.approx(np.sqrt(6 / 3))
    assert m["median_error"] == pytest.approx(1.0)


def test_pairs_with_a_missing_value_are_dropped_not_zero_filled():
    m = metrics(np.array([10.0, np.nan]), np.array([9.0, 5.0]))
    assert m["n"] == 1
    assert m["bias"] == pytest.approx(1.0)


def test_empty_comparison_reports_n_zero_rather_than_raising():
    m = metrics(np.array([np.nan]), np.array([np.nan]))
    assert m["n"] == 0
    assert np.isnan(m["mae"])


def test_nmad_resists_an_outlier_that_moves_rmse():
    clean = np.concatenate([np.zeros(50), np.zeros(50)])
    dirty = clean.copy()
    dirty[0] = 100.0
    ref = np.zeros(100)
    assert metrics(dirty, ref)["rmse"] > 5 * metrics(clean, ref)["rmse"] + 1
    assert metrics(dirty, ref)["nmad"] == pytest.approx(0.0, abs=1e-9)


def test_mismatched_shapes_are_rejected():
    with pytest.raises(ValueError, match="share a shape"):
        metrics(np.array([1.0, 2.0]), np.array([1.0]))


def test_bootstrap_interval_brackets_the_point_estimate():
    rng = np.random.default_rng(0)
    pred = 20.0 + rng.normal(0, 2, 200)
    ref = np.full(200, 20.0)
    point = metrics(pred, ref)["mae"]
    lo, hi = bootstrap_ci(pred, ref, "mae", n_boot=500, seed=42)
    assert lo < point < hi


def test_bootstrap_is_reproducible_under_a_fixed_seed():
    rng = np.random.default_rng(1)
    pred, ref = 20 + rng.normal(0, 2, 60), np.full(60, 20.0)
    assert bootstrap_ci(pred, ref, n_boot=200, seed=7) == bootstrap_ci(
        pred, ref, n_boot=200, seed=7
    )


def test_bootstrap_refuses_a_sample_too_small_to_mean_anything():
    lo, hi = bootstrap_ci(np.array([1.0, 2.0]), np.array([1.0, 1.0]), min_n=5)
    assert np.isnan(lo) and np.isnan(hi)


def _reference_frame(n_per_district=15, seed=0):
    rng = np.random.default_rng(seed)
    districts = ["bab_el_oued", "casbah", "telemly"]
    rows = []
    for d in districts:
        ref = rng.uniform(8, 25, n_per_district)
        rows.append(
            pd.DataFrame(
                {
                    "district": d,
                    "h_ref": ref,
                    "h_good": ref + rng.normal(0, 1, n_per_district),
                    "h_bad": ref + rng.normal(6, 4, n_per_district),
                }
            )
        )
    return pd.concat(rows, ignore_index=True)


def test_metrics_table_covers_every_district_and_source_plus_a_pooled_row():
    df = _reference_frame()
    table = metrics_table(df, ["h_good", "h_bad"], n_boot=200)
    assert set(table["district"]) == {"bab_el_oued", "casbah", "telemly", "all"}
    assert len(table) == 4 * 2
    assert {"n", "bias", "mae", "rmse", "nmad", "mae_ci_lo", "mae_ci_hi"} <= set(table.columns)


def test_metrics_table_separates_a_good_source_from_a_bad_one():
    table = metrics_table(_reference_frame(), ["h_good", "h_bad"], n_boot=200)
    pooled = table[table["district"] == "all"].set_index("source")
    assert pooled.loc["h_good", "mae"] < pooled.loc["h_bad", "mae"]


def test_split_is_stratified_across_every_district():
    df = _reference_frame(n_per_district=20)
    out = split_reference(df, tune_fraction=0.4, seed=42)
    counts = out.groupby(["district", "split"]).size().unstack(fill_value=0)
    assert (counts["tune"] == 8).all()
    assert (counts["test"] == 12).all()


def test_split_is_deterministic_under_a_fixed_seed():
    df = _reference_frame()
    assert (split_reference(df, 0.4, 42)["split"] == split_reference(df, 0.4, 42)["split"]).all()


def test_split_changes_with_the_seed():
    df = _reference_frame(n_per_district=30)
    a = split_reference(df, 0.4, 42)["split"]
    b = split_reference(df, 0.4, 7)["split"]
    assert not (a == b).all()


def test_split_rejects_a_degenerate_fraction():
    with pytest.raises(ValueError, match="must be in"):
        split_reference(_reference_frame(), tune_fraction=1.0, seed=42)


def test_calibration_counts_references_inside_the_sigma_band():
    pred = np.array([10.0, 10.0, 10.0, 10.0])
    ref = np.array([10.5, 10.5, 13.0, 13.0])
    sigma = np.ones(4)
    out = calibration(pred, ref, sigma)
    assert out["n"] == 4
    assert out["share_within"] == pytest.approx(0.5)


def test_calibration_ignores_non_positive_sigma():
    out = calibration(np.array([10.0, 10.0]), np.array([10.0, 10.0]), np.array([1.0, 0.0]))
    assert out["n"] == 1
