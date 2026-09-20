"""The 2.5D viewer: solar geometry, terrain construction and rendered output.

The lighting is the part that can be wrong without looking wrong, so the sun is
checked against facts that hold regardless of implementation: at solar noon the sun
is due south, and its peak elevation is 90 - |latitude - declination|.

The headless browser render is marked ``slow`` and skips when Playwright or a
Chromium build is unavailable, so the ordinary suite stays hermetic.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

viewer_template = pytest.importorskip("viewer_template")

ALGIERS_LAT = 36.7538
AXIAL_TILT = 23.44


def _peak(day: int):
    """Return (hour, azimuth, elevation) at the day's highest sun."""
    samples = [
        (h / 60.0, *viewer_template.solar_position(day, h / 60.0)) for h in range(5 * 60, 20 * 60)
    ]
    return max(samples, key=lambda s: s[2])


@pytest.mark.parametrize("day", [80, 166, 266, 355])
def test_sun_is_due_south_at_solar_noon(day):
    """At 36.8 N the sun crosses the meridian to the south, every day of the year."""
    _, azimuth, _ = _peak(day)
    assert azimuth == pytest.approx(180.0, abs=1.5)


def test_peak_elevation_matches_declination_at_the_solstices():
    _, _, june = _peak(166)
    _, _, december = _peak(355)
    assert june == pytest.approx(90 - (ALGIERS_LAT - AXIAL_TILT), abs=0.6)
    assert december == pytest.approx(90 - (ALGIERS_LAT + AXIAL_TILT), abs=0.6)


def test_equinox_peak_elevation_is_ninety_minus_latitude():
    _, _, march = _peak(80)
    assert march == pytest.approx(90 - ALGIERS_LAT, abs=0.8)


def test_sun_rises_in_the_east_and_sets_in_the_west():
    """A flipped azimuth would light every wall from the wrong side."""
    morning_az, morning_el = viewer_template.solar_position(166, 8.0)
    evening_az, evening_el = viewer_template.solar_position(166, 18.0)
    assert morning_el > 0 and evening_el > 0
    assert 45 < morning_az < 135  # eastern half
    assert 225 < evening_az < 315  # western half


def test_sun_is_below_the_horizon_at_night():
    _, elevation = viewer_template.solar_position(355, 2.0)
    assert elevation < 0


def _fixture_buildings(n=60, seed=0):
    """A small synthetic block layout, shaped like the real payload."""
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        cx = float(rng.uniform(-200, 200))
        cz = float(rng.uniform(-200, 200))
        w, d = 8.0, 10.0
        pts = [
            [cx - w, cz - d],
            [cx + w, cz - d],
            [cx + w, cz + d],
            [cx - w, cz + d],
            [cx - w, cz - d],
        ]
        y = float(rng.uniform(0, 80))
        h = float(rng.uniform(4, 25))
        out.append(
            {
                "bid": f"b{i:04d}",
                "district": "casbah",
                "pts": pts,
                "cx": cx,
                "cz": cz,
                "h": h,
                "h_ens": h,
                "h_sd": 1.0,
                "y": y,
                "z_roof": y + h,
                "z_base": y,
                "slope": float(rng.uniform(0, 20)),
                "roof_hex": "#b98b6a",
                "shared": float(rng.uniform(0, 1)),
                "w_gap": float(rng.uniform(1, 30)),
                "area": w * d * 4,
                "dh": 0.0,
                "growth": 0,
            }
        )
    return out


def test_terrain_grid_covers_the_buildings():
    buildings = _fixture_buildings()
    terrain = viewer_template.build_terrain(buildings, cell_m=20.0)
    assert terrain["nx"] > 1 and terrain["nz"] > 1
    assert len(terrain["h"]) == terrain["nx"] * terrain["nz"]
    assert terrain["x0"] <= min(b["cx"] for b in buildings)
    assert terrain["z0"] <= min(b["cz"] for b in buildings)


def test_terrain_spans_the_observed_elevation_range():
    buildings = _fixture_buildings()
    terrain = viewer_template.build_terrain(buildings, cell_m=20.0)
    heights = np.array(terrain["h"])
    observed = np.array([b["y"] for b in buildings])
    # Smoothing pulls the extremes in; it must not invent elevations beyond them.
    assert heights.min() >= observed.min() - 1.0
    assert heights.max() <= observed.max() + 1.0


def test_terrain_masks_cells_far_from_any_building():
    """Ground nobody built on is extrapolation, and must not be drawn as terrain."""
    buildings = _fixture_buildings()
    terrain = viewer_template.build_terrain(buildings, cell_m=20.0, pad_m=400.0, mask_m=100.0)
    mask = np.array(terrain["mask"])
    assert mask.sum() > 0
    assert mask.sum() < mask.size  # something was masked out
    assert all(0.0 <= f <= 1.0 for f in terrain["fade"])


def test_render_html_embeds_the_data_and_the_sun():
    buildings = _fixture_buildings(12)
    terrain = viewer_template.build_terrain(buildings, cell_m=25.0)
    html = viewer_template.render_html(buildings, terrain, day_of_year=166, hour_local=16.0)

    assert html.lstrip().startswith("<!DOCTYPE html>")
    assert "__BUILDINGS__" not in html and "__TERRAIN__" not in html
    assert "__AZ__" not in html and "__LAT__" not in html
    assert buildings[0]["bid"] in html
    azimuth, _ = viewer_template.solar_position(166, 16.0)
    assert f"{azimuth:.2f}" in html


def test_render_html_is_self_contained():
    """It has to open from a file:// path on a machine with no network."""
    buildings = _fixture_buildings(5)
    html = viewer_template.render_html(buildings, viewer_template.build_terrain(buildings, 30.0))
    for remote in ("http://", "https://", "//cdn", "src="):
        assert remote not in html, f"viewer must not reference {remote!r}"


@pytest.mark.slow
def test_viewer_renders_without_javascript_errors(tmp_path):
    """Render it in a real browser and require a non-trivial, error-free frame."""
    playwright = pytest.importorskip("playwright.sync_api")
    builds = sorted(Path("/opt/pw-browsers").glob("chromium-*/chrome-linux/chrome"))
    if not builds:
        pytest.skip("no Chromium build available")

    buildings = _fixture_buildings(80)
    terrain = viewer_template.build_terrain(buildings, cell_m=20.0)
    page_path = tmp_path / "viewer.html"
    page_path.write_text(viewer_template.render_html(buildings, terrain), encoding="utf-8")

    errors: list[str] = []
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(builds[0]), args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 900, "height": 600})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(page_path.as_uri())
        page.wait_for_timeout(1500)

        drawn = page.evaluate(
            "() => { const d = document.getElementById('c')"
            ".getContext('2d').getImageData(0, 0, window.innerWidth, window.innerHeight).data;"
            " const s = new Set(); for (let i = 0; i < d.length; i += 4)"
            " s.add((d[i] << 16) | (d[i+1] << 8) | d[i+2]); return s.size; }"
        )
        browser.close()

    assert not errors, f"viewer raised: {errors[:3]}"
    # A blank or single-colour canvas would mean the scene never drew.
    assert drawn > 200, f"only {drawn} distinct colours rendered"
