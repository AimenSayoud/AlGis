"""The terrain-resolution audit must be able to tell a plane from a staircase.

The whole claim in T-003 rests on one statistic: how far the terrain departs from a
tilted plane at the scale of adjacent buildings. If that statistic cannot separate a
genuinely terraced surface from a smooth slope, the finding means nothing. These
tests build both surfaces and require it to.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

analyse_terrain_resolution = pytest.importorskip("analyse_terrain_resolution")
analyse = analyse_terrain_resolution.analyse


def _grid(n_side=24, spacing=11.0, elevation=None, district="casbah"):
    """A regular block layout with a caller-supplied ground surface."""
    out = []
    for i in range(n_side):
        for j in range(n_side):
            x, z = i * spacing, j * spacing
            out.append({"district": district, "cx": x, "cz": z, "z_base": elevation(x, z)})
    return out


GRADIENT = 0.16  # the Casbah's measured 16 % regional slope


def test_a_tilted_plane_reads_as_locally_flat():
    """The null case: a perfectly planar hillside must read as planar."""
    stats = analyse(_grid(elevation=lambda x, _z: GRADIENT * x), dtm_cell_m=30.0)
    assert stats["local_roughness_m"] == pytest.approx(0.0, abs=0.01)
    assert stats["regional_gradient_pct"] == pytest.approx(16.0, abs=0.1)
    assert stats["plane_rms_residual_m"] == pytest.approx(0.0, abs=0.01)


def test_a_terraced_surface_shows_a_clear_excess():
    """A staircase of 3 m terraces every 22 m must be distinguishable from a ramp."""

    def terraced(x, _z):
        return 3.0 * np.floor(x / 22.0)

    stats = analyse(_grid(elevation=terraced), dtm_cell_m=30.0)
    assert stats["local_roughness_m"] > 0.4


def test_terracing_is_detected_even_under_the_same_regional_gradient():
    """The decisive case.

    A ramp and a staircase with identical average gradient are indistinguishable by
    slope alone; the statistic has to separate them, or the Casbah result is an
    artefact of it measuring gradient by another name.
    """
    ramp = _grid(elevation=lambda x, _z: GRADIENT * x)
    stairs = _grid(elevation=lambda x, _z: 3.52 * np.floor(x / 22.0))

    ramp_stats = analyse(ramp, dtm_cell_m=30.0)
    stair_stats = analyse(stairs, dtm_cell_m=30.0)

    # Same average slope ...
    assert stair_stats["regional_gradient_pct"] == pytest.approx(
        ramp_stats["regional_gradient_pct"], abs=1.0
    )
    # ... but only one of them is locally flat.
    assert ramp_stats["local_roughness_m"] < 0.02
    assert stair_stats["local_roughness_m"] > 0.4


def test_random_roughness_is_detected():
    rng = np.random.default_rng(0)
    rough = _grid(elevation=lambda x, _z: GRADIENT * x + rng.normal(0, 2.0))
    assert analyse(rough, dtm_cell_m=30.0)["local_roughness_m"] > 0.5


def test_building_density_per_pixel_is_counted_correctly():
    """Three buildings 11 m apart fall inside one 30 m pixel."""
    buildings = [
        {"district": "casbah", "cx": x, "cz": 0.0, "z_base": 0.0} for x in (0.0, 11.0, 22.0)
    ]
    stats = analyse(buildings, dtm_cell_m=30.0)
    assert stats["n_buildings"] == 3
    assert stats["dtm_pixels_covered"] == 1
    assert stats["buildings_per_dtm_pixel"] == pytest.approx(3.0)


def test_relief_is_reported_from_the_observed_bases():
    buildings = _grid(n_side=6, elevation=lambda x, _z: GRADIENT * x)
    stats = analyse(buildings, dtm_cell_m=30.0)
    bases = [b["z_base"] for b in buildings]
    assert stats["relief_m"] == pytest.approx(max(bases) - min(bases))
    assert stats["z_base_min"] == pytest.approx(min(bases))


def test_a_sample_too_small_to_fit_reports_only_density():
    """Below the fitting threshold it must report nothing rather than noise."""
    stats = analyse(
        [{"district": "casbah", "cx": float(i), "cz": 0.0, "z_base": 0.0} for i in range(5)],
        dtm_cell_m=30.0,
    )
    assert "local_roughness_m" not in stats
    assert stats["n_buildings"] == 5
