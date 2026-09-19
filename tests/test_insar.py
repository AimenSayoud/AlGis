"""LOS geometry and ascending/descending decomposition.

The round-trip test alone would pass under a flipped sign convention, so these also
assert the *physical* facts: an ascending Sentinel-1 pass looks west, a descending one
looks east, and motion towards the satellite is positive.
"""

from __future__ import annotations

import numpy as np
import pytest

from alger3d.insar import (
    ASCENDING_HEADING_DEG,
    DESCENDING_HEADING_DEG,
    decompose_up_east,
    decompose_up_east_sigma,
    los_unit_vector,
    mintpy_azimuth_to_heading,
    project_to_los,
    significance_flag,
)


def test_los_vector_is_a_unit_vector():
    geom = los_unit_vector(39.0, ASCENDING_HEADING_DEG)
    assert bool(geom.is_unit)


def test_ascending_looks_west_so_east_motion_moves_away():
    """Sign anchor. Ascending heading ≈ 347°, right-looking → satellite to the west."""
    assert los_unit_vector(39.0, ASCENDING_HEADING_DEG).east < 0


def test_descending_looks_east_so_east_motion_approaches():
    assert los_unit_vector(39.0, DESCENDING_HEADING_DEG).east > 0


def test_uplift_is_positive_in_line_of_sight():
    geom = los_unit_vector(39.0, ASCENDING_HEADING_DEG)
    assert project_to_los(0.0, 0.0, 10.0, geom) > 0


def test_decomposition_recovers_known_velocities():
    asc = los_unit_vector(39.0, ASCENDING_HEADING_DEG)
    desc = los_unit_vector(39.0, DESCENDING_HEADING_DEG)
    v_up_true = np.array([-8.0, 3.0, 0.0])
    v_east_true = np.array([2.0, -5.0, 0.0])

    los_asc = project_to_los(v_east_true, np.zeros(3), v_up_true, asc)
    los_desc = project_to_los(v_east_true, np.zeros(3), v_up_true, desc)
    v_up, v_east = decompose_up_east(los_asc, los_desc, asc, desc)

    assert v_up == pytest.approx(v_up_true, abs=1e-9)
    assert v_east == pytest.approx(v_east_true, abs=1e-9)


def test_decomposition_survives_differing_incidence_angles():
    asc = los_unit_vector(34.0, ASCENDING_HEADING_DEG)
    desc = los_unit_vector(43.0, DESCENDING_HEADING_DEG)
    los_asc = project_to_los(np.array([4.0]), np.zeros(1), np.array([-6.0]), asc)
    los_desc = project_to_los(np.array([4.0]), np.zeros(1), np.array([-6.0]), desc)
    v_up, v_east = decompose_up_east(los_asc, los_desc, asc, desc)
    assert v_up[0] == pytest.approx(-6.0, abs=1e-9)
    assert v_east[0] == pytest.approx(4.0, abs=1e-9)


def test_north_motion_leaks_into_the_estimate_as_documented():
    """SAR barely sees north-south motion; the decomposition assumes it is zero."""
    asc = los_unit_vector(39.0, ASCENDING_HEADING_DEG)
    desc = los_unit_vector(39.0, DESCENDING_HEADING_DEG)
    los_asc = project_to_los(np.array([0.0]), np.array([10.0]), np.array([0.0]), asc)
    los_desc = project_to_los(np.array([0.0]), np.array([10.0]), np.array([0.0]), desc)
    v_up, v_east = decompose_up_east(los_asc, los_desc, asc, desc)
    assert abs(v_up[0]) > 0.1  # the leakage is real, and it lands in the vertical
    assert v_east[0] == pytest.approx(0.0, abs=1e-9)


def test_two_similar_geometries_give_nan_not_amplified_noise():
    asc = los_unit_vector(39.0, ASCENDING_HEADING_DEG)
    almost = los_unit_vector(39.0, ASCENDING_HEADING_DEG + 0.5)
    v_up, v_east = decompose_up_east(np.array([1.0]), np.array([1.0]), asc, almost)
    assert np.isnan(v_up[0]) and np.isnan(v_east[0])


def test_sigma_propagation_is_positive_and_inflates_the_east_component():
    asc = los_unit_vector(39.0, ASCENDING_HEADING_DEG)
    desc = los_unit_vector(39.0, DESCENDING_HEADING_DEG)
    s_up, s_east = decompose_up_east_sigma(np.array([1.0]), np.array([1.0]), asc, desc)
    assert s_up[0] > 0 and s_east[0] > 0
    # Near-vertical looking geometries constrain the vertical better than the horizontal.
    assert s_east[0] > s_up[0]


def test_mintpy_azimuth_maps_onto_the_nominal_headings():
    """A conversion that lands far from 347°/193° means the convention changed."""
    assert float(mintpy_azimuth_to_heading(102.0)) == pytest.approx(ASCENDING_HEADING_DEG, abs=2.0)
    assert float(mintpy_azimuth_to_heading(-102.0)) == pytest.approx(
        DESCENDING_HEADING_DEG, abs=2.0
    )


def test_invalid_incidence_angle_is_rejected():
    with pytest.raises(ValueError, match="between 0"):
        los_unit_vector(0.0, ASCENDING_HEADING_DEG)
    with pytest.raises(ValueError, match="between 0"):
        los_unit_vector(90.0, ASCENDING_HEADING_DEG)


def test_unknown_look_side_is_rejected():
    with pytest.raises(ValueError, match=r"right.*left"):
        los_unit_vector(39.0, 347.0, look="up")


def test_significance_flag_uses_the_stable_area_spread():
    flags = significance_flag(np.array([1.0, 5.0, np.nan]), reference_sigma=2.0, k=2.0)
    assert list(flags) == [False, True, False]


def test_significance_flag_rejects_a_non_positive_sigma():
    with pytest.raises(ValueError, match="positive"):
        significance_flag(np.array([1.0]), reference_sigma=0.0)
