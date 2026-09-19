"""QA assertions must be loud and specific."""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Polygon, box

from alger3d.qa import (
    QAError,
    QAReport,
    assert_finite_share,
    assert_no_missing,
    assert_range,
    assert_unique,
    assert_valid_geometry,
)


def test_unique_ids_pass():
    assert_unique(["a", "b", "c"])


def test_duplicate_ids_are_named_in_the_error():
    with pytest.raises(QAError, match="bid is not unique"):
        assert_unique(["a", "b", "a"], name="bid")


def test_range_reports_the_count_and_the_observed_extremes():
    with pytest.raises(QAError, match=r"1/2 values outside \[0, 10\].*200"):
        assert_range([1, 200], 0, 10, "h_ens")


def test_range_tolerates_nan_by_default():
    assert_range([1.0, np.nan], 0, 10)


def test_range_can_be_told_to_reject_nan():
    with pytest.raises(QAError, match="NaN"):
        assert_range([1.0, np.nan], 0, 10, allow_nan=False)


def test_finite_share_returns_the_observed_share():
    assert assert_finite_share([1.0, 2.0, np.nan, 4.0], 0.5) == pytest.approx(0.75)


def test_finite_share_fails_below_the_threshold():
    with pytest.raises(QAError, match=r"only 50\.0% finite"):
        assert_finite_share([1.0, np.nan], 0.95, "z_base")


def test_missing_required_column_is_reported():
    with pytest.raises(QAError, match=r"missing columns \['z_base'\]"):
        assert_no_missing(pd.DataFrame({"bid": [1]}), ["bid", "z_base"])


def test_nulls_in_required_columns_are_reported():
    with pytest.raises(QAError, match="nulls in required columns"):
        assert_no_missing(pd.DataFrame({"bid": [1, None]}), ["bid"])


def test_invalid_geometry_is_counted():
    bowtie = Polygon([(0, 0), (1, 1), (1, 0), (0, 1)])
    gdf = gpd.GeoDataFrame({"a": [1]}, geometry=[bowtie], crs="EPSG:32631")
    with pytest.raises(QAError, match="invalid geometries"):
        assert_valid_geometry(gdf)


def test_valid_geometry_passes():
    assert_valid_geometry(gpd.GeoDataFrame({"a": [1]}, geometry=[box(0, 0, 1, 1)]))


def test_report_collects_every_failure_before_raising():
    report = QAReport("p4")
    report.check("finite z_base", lambda: assert_finite_share([1.0, 2.0], 1.0))
    report.check("height range", lambda: assert_range([500.0], 0, 120, "h"))
    report.check("unique bid", lambda: assert_unique(["a", "a"]))

    assert not report.passed
    assert len(report.failures) == 2
    with pytest.raises(QAError) as excinfo:
        report.raise_if_failed()
    # Both failures appear, so one run surfaces every problem.
    assert "height range" in str(excinfo.value)
    assert "unique bid" in str(excinfo.value)
    assert "1/3 passed" in str(excinfo.value)


def test_report_with_no_failures_does_not_raise():
    report = QAReport("p4")
    report.check("ok", lambda: assert_range([1.0], 0, 10))
    report.raise_if_failed()
    assert report.passed
