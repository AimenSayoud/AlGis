"""Morphometric predictors on a synthetic medina block."""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import box

from alger3d.morphometrics import (
    compactness,
    hw_ratio,
    merged_block_flag,
    morphometrics_frame,
    shared_wall_and_gap,
)


def test_compactness_of_a_square_is_pi_over_four(terrace_row):
    assert compactness(terrace_row)[0] == pytest.approx(np.pi / 4, abs=1e-9)


def test_compactness_of_a_circle_is_one():
    circle = gpd.GeoDataFrame(
        {"bid": ["c"]},
        geometry=[box(0, 0, 1, 1).centroid.buffer(10, quad_segs=256)],
        crs="EPSG:32631",
    )
    assert compactness(circle)[0] == pytest.approx(1.0, abs=1e-3)


def test_gap_recovers_a_known_three_metre_alley(terrace_row):
    """The headline morphometric: w_gap must read the canyon, not the house next door."""
    _, gap = shared_wall_and_gap(terrace_row, step_m=0.5, tol_m=0.5, gap_max_m=40.0)
    assert gap == pytest.approx(np.full(6, 3.0), abs=0.05)


def test_gap_recovers_a_wide_street():
    wide = gpd.GeoDataFrame(
        {"bid": ["a", "b"]},
        geometry=[box(0, 0, 10, 10), box(0, 22, 10, 32)],
        crs="EPSG:32631",
    )
    _, gap = shared_wall_and_gap(wide, step_m=0.5, tol_m=0.5, gap_max_m=40.0)
    assert gap == pytest.approx(np.full(2, 12.0), abs=0.05)


def test_nearest_neighbour_distance_would_get_the_street_wrong():
    """Documents why the outward-normal ray cast exists.

    A row of narrow terraced houses across a wide street: measuring to the nearest
    building in any direction reports the neighbour a few metres along the row, while
    the façade actually faces a 12 m street. The ray cast gets the street.
    """
    from shapely import distance, get_coordinates, points, segmentize

    south = [box(x, 0, x + 6, 10) for x in (0, 6, 12)]
    north = [box(x, 22, x + 6, 32) for x in (0, 6, 12)]
    row = gpd.GeoDataFrame({"bid": list("abcdef")}, geometry=south + north, crs="EPSG:32631")

    geoms = row.geometry.to_numpy()
    middle = geoms[1]
    samples = points(get_coordinates(segmentize(middle.exterior, 0.5)))
    d = np.min(np.stack([distance(samples, g) for i, g in enumerate(geoms) if i != 1]), axis=0)
    naive = float(np.median(d[d >= 0.5]))

    _, gap = shared_wall_and_gap(row, step_m=0.5, tol_m=0.5, gap_max_m=40.0)

    assert gap[1] == pytest.approx(12.0, abs=0.05)  # the ray cast finds the street
    assert naive < 6.0  # the nearest-neighbour proxy does not
    assert gap[1] > 2 * naive


def test_isolated_building_reports_no_party_walls_and_the_ceiling_gap():
    lone = gpd.GeoDataFrame({"bid": ["z"]}, geometry=[box(0, 0, 10, 10)], crs="EPSG:32631")
    shared, gap = shared_wall_and_gap(lone, step_m=0.5, tol_m=0.5, gap_max_m=40.0)
    assert shared[0] == 0.0
    assert gap[0] == 40.0


def test_terraced_middle_house_shares_more_wall_than_an_end_house(terrace_row):
    shared, _ = shared_wall_and_gap(terrace_row, step_m=0.5, tol_m=0.5, gap_max_m=40.0)
    assert shared[1] > shared[0]  # middle shares two sides, end shares one
    assert shared[1] == pytest.approx(0.5, abs=0.06)
    assert shared[0] == pytest.approx(0.25, abs=0.06)


def test_empty_layer_is_handled():
    empty = gpd.GeoDataFrame({"bid": []}, geometry=[], crs="EPSG:32631")
    shared, gap = shared_wall_and_gap(empty)
    assert shared.size == 0 and gap.size == 0


def test_hw_ratio_floors_the_gap_so_a_zero_alley_is_not_infinite():
    assert np.isfinite(hw_ratio(np.array([15.0]), np.array([0.0]), w_min_m=1.0)[0])
    assert hw_ratio(np.array([15.0]), np.array([3.0]))[0] == pytest.approx(5.0)


def test_merged_block_flag_only_fires_inside_the_medina():
    gdf = gpd.GeoDataFrame(
        {"bid": ["a", "b", "c"], "district": ["casbah", "casbah", "telemly"]},
        geometry=[box(0, 0, 10, 10), box(20, 0, 60, 40), box(100, 0, 140, 40)],
        crs="EPSG:32631",
    )
    flags = merged_block_flag(gdf, "district", "casbah", area_threshold_m2=600)
    assert list(flags) == [False, True, False]


def test_morphometrics_frame_carries_every_predictor(terrace_row):
    frame = morphometrics_frame(terrace_row, step_m=0.5)
    assert set(frame.columns) == {
        "bid",
        "area_m2",
        "perimeter_m",
        "compactness",
        "shared_wall_ratio",
        "w_gap",
    }
    assert len(frame) == len(terrace_row)
    assert frame["area_m2"].iloc[0] == pytest.approx(100.0)
