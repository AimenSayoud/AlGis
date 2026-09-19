"""Height extraction, the ensemble, and the MapLibre render contract.

These are the tests that catch the two errors the project plan calls fatal: computing a
roof from ``z_base + h`` instead of ``DTM + h``, and handing a renderer a height that
is not measured from the terrain it uses.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alger3d.heights import (
    absolute_roof_raster,
    clip_height,
    ensemble,
    height_from_levels,
    render_height_maplibre,
    robust_core,
    roof_from_zonal,
)
from alger3d.terrain import base_attributes


def _flat_roof_over(sloping_dtm, roof_z=120.0):
    """A flat roof at a known absolute elevation, expressed as height above ground."""
    import xarray as xr

    xx, yy = np.meshgrid(sloping_dtm.x.values, sloping_dtm.y.values)
    inside = (xx > 40) & (xx < 60) & (yy > 40) & (yy < 60)
    h = xr.where(inside, roof_z - sloping_dtm, np.nan)
    return h.rio.write_crs("EPSG:32631")


def test_roof_from_dtm_plus_height_recovers_the_flat_roof(sloping_dtm):
    """The core contract: z_abs = DTM + h is flat for a flat roof on a slope."""
    h = _flat_roof_over(sloping_dtm, roof_z=120.0)
    z_abs = absolute_roof_raster(h, sloping_dtm)
    assert np.nanmedian(z_abs.values) == pytest.approx(120.0, abs=0.05)
    assert np.nanstd(z_abs.values) == pytest.approx(0.0, abs=0.05)


def test_roof_from_base_plus_height_would_not_be_flat(sloping_dtm, square_building):
    """Guards the alternative that looks equivalent and is not.

    Adding a single base elevation to a per-pixel height reproduces the terrain slope
    in the roof surface — a 5 m spread across this footprint.
    """
    h = _flat_roof_over(sloping_dtm, roof_z=120.0)
    attrs = base_attributes(square_building, sloping_dtm, step_m=1.0, q=0.0)
    wrong = h + attrs.z_base[0]
    assert np.nanstd(wrong.values) > 1.0


def test_maplibre_render_height_puts_the_roof_back_where_it_belongs(sloping_dtm, square_building):
    """terrain(centroid) + render_h must equal the true absolute roof."""
    roof_z = 120.0
    attrs = base_attributes(square_building, sloping_dtm, step_m=1.0, q=0.0)
    render_h = render_height_maplibre(np.array([roof_z]), attrs.z_ground_centroid)
    assert float(attrs.z_ground_centroid[0] + render_h[0]) == pytest.approx(roof_z, abs=0.01)


def test_maplibre_basement_covers_this_buildings_downhill_drop(sloping_dtm, square_building):
    """The 10 m automatic basement is enough here; test_terrain checks when it is not."""
    attrs = base_attributes(square_building, sloping_dtm, step_m=1.0, q=0.0)
    assert attrs.z_ground_centroid[0] - 10.0 <= attrs.z_min[0]


def test_render_height_never_returns_a_negative_base():
    """ADR-0005: negative bases are clamped by MapLibre, so they are never produced."""
    assert render_height_maplibre(np.array([100.0]), np.array([120.0]), min_h=2.5)[0] == 2.5


def test_render_height_propagates_nan_rather_than_inventing_a_stump():
    out = render_height_maplibre(np.array([np.nan]), np.array([100.0]))
    assert np.isnan(out[0])


def test_erosion_shrinks_a_large_footprint(square_building):
    core = robust_core(square_building, erode_m=1.0, min_core_area_m2=12)
    assert core.geometry.area.iloc[0] == pytest.approx(18 * 18, abs=1e-6)
    assert not core["flag_eroded_fallback"].iloc[0]


def test_erosion_falls_back_when_the_core_would_collapse():
    """The narrow Casbah houses. The fallback is flagged, not silent."""
    import geopandas as gpd
    from shapely.geometry import box

    tiny = gpd.GeoDataFrame({"bid": ["t"]}, geometry=[box(0, 0, 3, 3)], crs="EPSG:32631")
    core = robust_core(tiny, erode_m=1.0, min_core_area_m2=12)
    assert core.geometry.area.iloc[0] == pytest.approx(9.0)
    assert core["flag_eroded_fallback"].iloc[0]


def test_zero_erosion_is_a_no_op(square_building):
    core = robust_core(square_building, erode_m=0.0, min_core_area_m2=12)
    assert core.geometry.area.iloc[0] == pytest.approx(400.0)
    assert not core["flag_eroded_fallback"].any()


def test_implausible_heights_are_discarded_not_clamped():
    out = clip_height(np.array([1.0, 15.0, 300.0]), 2.5, 120.0)
    assert np.isnan(out[0]) and np.isnan(out[2])
    assert out[1] == 15.0


def test_roof_from_zonal_subtracts_the_base():
    out = roof_from_zonal(np.array([120.0]), np.array([110.0]), 2.5, 120.0)
    assert out[0] == pytest.approx(10.0)


def test_height_from_levels_matches_the_reference_convention():
    """OSM levels and the P6a photo reference must use the same conversion."""
    assert height_from_levels(np.array([4.0]), 3.0, 0.75, 1.0)[0] == pytest.approx(13.75)
    assert np.isnan(height_from_levels(np.array([np.nan]), 3.0)[0])


def test_ensemble_median_ignores_missing_sources():
    df = pd.DataFrame({"h_a": [10.0, np.nan], "h_b": [12.0, np.nan], "h_c": [11.0, 8.0]})
    result = ensemble(df, ["h_a", "h_b", "h_c"])
    assert result.h_ens[0] == pytest.approx(11.0)
    assert result.h_ens[1] == pytest.approx(8.0)
    assert list(result.n_src) == [3, 1]


def test_ensemble_median_resists_one_badly_wrong_source():
    """The expected medina failure mode: one product wildly off, two agreeing."""
    df = pd.DataFrame({"h_a": [10.0], "h_b": [11.0], "h_c": [90.0]})
    assert ensemble(df, ["h_a", "h_b", "h_c"]).h_ens[0] == pytest.approx(11.0)


def test_single_source_reports_no_spread():
    df = pd.DataFrame({"h_a": [10.0], "h_b": [np.nan]})
    assert np.isnan(ensemble(df, ["h_a", "h_b"]).h_sd[0])


def test_building_with_no_source_survives_as_nan():
    """Completeness stays measurable only if unsupported buildings are not dropped."""
    df = pd.DataFrame({"h_a": [np.nan], "h_b": [np.nan]})
    result = ensemble(df, ["h_a", "h_b"])
    assert np.isnan(result.h_ens[0])
    assert result.n_src[0] == 0


def test_weighted_ensemble_honours_the_weights():
    df = pd.DataFrame({"h_a": [10.0], "h_b": [20.0]})
    result = ensemble(df, ["h_a", "h_b"], weights={"h_a": 3.0, "h_b": 1.0})
    assert result.h_ens[0] == pytest.approx(12.5)


def test_weighted_ensemble_renormalises_when_a_source_is_missing():
    df = pd.DataFrame({"h_a": [10.0], "h_b": [np.nan]})
    result = ensemble(df, ["h_a", "h_b"], weights={"h_a": 3.0, "h_b": 1.0})
    assert result.h_ens[0] == pytest.approx(10.0)


def test_negative_weights_are_rejected():
    df = pd.DataFrame({"h_a": [10.0], "h_b": [20.0]})
    with pytest.raises(ValueError, match="non-negative"):
        ensemble(df, ["h_a", "h_b"], weights={"h_a": -1.0, "h_b": 1.0})


def test_unknown_ensemble_column_raises():
    with pytest.raises(KeyError, match="not in the table"):
        ensemble(pd.DataFrame({"h_a": [1.0]}), ["h_a", "h_missing"])
