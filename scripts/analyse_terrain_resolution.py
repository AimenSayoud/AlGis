#!/usr/bin/env python3
"""Measure how much of the hillside form the terrain model actually resolves.

The transect is the point of this study: Bab El Oued at the shore, the Casbah
climbing the slope above it, Telemly on the ridge. Heights are computed as
``z_roof - z_base``, so the terrain is not background — it is half the measurement.

This asks three questions of it and writes the answers to the metrics registry:

1. **Density.** How many buildings share one DTM pixel? Where that number exceeds
   one, a building's base elevation is an interpolation of a neighbourhood value,
   not an independent measurement of the ground it stands on.

2. **Form.** At the scale of adjacent buildings, is the terrain distinguishable
   from a tilted plane? The Casbah is a terraced city — one house's roof terrace
   is the next house's street. If the surface is locally planar, that form is
   absent from the model regardless of how steep the regional gradient looks.

   Measured as **detrended local roughness**: fit a plane to each building's
   neighbourhood, and take the median absolute residual. A smooth ramp gives zero
   at any gradient; a staircase gives roughly half a riser. Comparing median
   neighbour steps instead would not work — a staircase has a *smaller* median step
   than a ramp of the same gradient, because most neighbours share a tread.

3. **Agreement.** How far does the DSM sit above the DTM under built areas? In a
   medina the ground is almost entirely covered, so a bare-earth product has no
   exposed ground to anchor to and must interpolate beneath the whole fabric.

Run it after P4. It writes only measurements; it changes no model.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from alger3d import registry
from alger3d.config import load_config

PHASE = "p4"

#: Neighbour search radius. Casbah houses sit about 11 m apart centre to centre,
#: so this captures genuinely adjacent buildings rather than the wider block.
NEIGHBOUR_RADIUS_M = 15.0

#: A Casbah terrace step is about one storey. Steps below this are the regional
#: gradient rather than terracing.
TERRACE_STEP_M = 3.0

#: Neighbourhood used for the local plane fit. Wide enough to hold several
#: buildings, narrow enough that a real terrace riser does not get absorbed as
#: regional gradient.
LOCAL_FIT_RADIUS_M = 30.0
MIN_POINTS_FOR_LOCAL_FIT = 6


def load_buildings(cfg, source: Path | None):
    """Load bid, district, centroid and z_base from P4 output, or a viewer payload.

    The viewer payload is accepted so this can be checked against an exported
    model on a machine that does not hold the 71 GB of raw data.
    """
    if source is not None and source.suffix == ".json":
        rows = json.loads(source.read_text(encoding="utf-8"))
        return [
            {"district": r["district"], "cx": r["cx"], "cz": r["cz"], "z_base": r["z_base"]}
            for r in rows
        ]

    import geopandas as gpd

    path = source or cfg.path("processed", "buildings_terrain_research.parquet")
    gdf = gpd.read_parquet(path)
    centroids = gdf.geometry.centroid
    return [
        {"district": d, "cx": float(x), "cz": float(y), "z_base": float(z)}
        for d, x, y, z in zip(
            gdf[cfg.get("aoi.district_column")], centroids.x, centroids.y, gdf["z_base"]
        )
        if np.isfinite(z)
    ]


def analyse(group: list[dict], dtm_cell_m: float) -> dict:
    """Return the resolution and form statistics for one district."""
    x = np.array([b["cx"] for b in group])
    z = np.array([b["cz"] for b in group])
    y = np.array([b["z_base"] for b in group])
    out: dict[str, float] = {"n_buildings": len(group)}

    # 1. Buildings per DTM pixel.
    cells = {(int(a // dtm_cell_m), int(b // dtm_cell_m)) for a, b in zip(x, z)}
    out["dtm_pixels_covered"] = len(cells)
    out["buildings_per_dtm_pixel"] = len(group) / len(cells)

    out["z_base_min"] = float(y.min())
    out["z_base_max"] = float(y.max())
    out["relief_m"] = float(y.max() - y.min())

    if len(group) < 20:
        return out

    # 2. Departure from a tilted plane, at neighbour scale.
    design = np.c_[x, z, np.ones(len(x))]
    coefficients, *_ = np.linalg.lstsq(design, y, rcond=None)
    plane = design @ coefficients

    gradient = float(np.hypot(coefficients[0], coefficients[1]))
    out["regional_gradient_pct"] = gradient * 100
    out["regional_gradient_deg"] = float(np.degrees(np.arctan(gradient)))
    out["plane_rms_residual_m"] = float((y - plane).std())

    tree = cKDTree(np.c_[x, z])

    # Detrended local roughness: how far the surface departs from its own local
    # plane. This is the statistic that separates a staircase from a ramp.
    residuals = []
    for idx in range(len(x)):
        near = tree.query_ball_point([x[idx], z[idx]], r=LOCAL_FIT_RADIUS_M)
        if len(near) < MIN_POINTS_FOR_LOCAL_FIT:
            continue
        near = np.array(near)
        local = np.c_[x[near], z[near], np.ones(len(near))]
        fit, *_ = np.linalg.lstsq(local, y[near], rcond=None)
        residuals.append(abs(y[idx] - (fit[0] * x[idx] + fit[1] * z[idx] + fit[2])))

    if residuals:
        out["n_local_fits"] = len(residuals)
        out["local_roughness_m"] = float(np.median(residuals))
        out["local_roughness_p90_m"] = float(np.percentile(residuals, 90))

    pairs = list(tree.query_pairs(r=NEIGHBOUR_RADIUS_M))
    if not pairs:
        return out
    i, j = np.array(pairs).T
    observed = np.abs(y[i] - y[j])

    out["n_neighbour_pairs"] = len(pairs)
    out["neighbour_separation_m"] = float(np.median(np.hypot(x[i] - x[j], z[i] - z[j])))
    out["neighbour_step_observed_m"] = float(np.median(observed))
    out["terrace_step_share"] = float((observed > TERRACE_STEP_M).mean())
    return out


def synthetic_grid(elevation, n_side=26, spacing=10.9):
    """A regular block layout on a caller-supplied ground surface."""
    return [
        {
            "district": "synthetic",
            "cx": i * spacing,
            "cz": j * spacing,
            "z_base": elevation(i * spacing, j * spacing),
        }
        for i in range(n_side)
        for j in range(n_side)
    ]


def calibrate(gradient=0.159, risers=(1.0, 1.5, 2.0, 3.0, 4.0)) -> None:
    """Print the roughness of surfaces whose step height is known.

    A roughness of 0.4 m means nothing on its own. This puts it on a scale: the same
    statistic measured on synthetic terraces of known riser height, at the same
    gradient and building spacing as the Casbah. The p90 is the usable column — the
    median is unstable when terrace edges happen to align with the building grid.
    """
    print(
        f"Detrended local roughness of known surfaces "
        f"({gradient * 100:.1f}% gradient, {10.9:.1f} m spacing)\n"
    )
    print(f"  {'surface':44} {'median':>9} {'p90':>8}")
    rows = [("perfectly smooth ramp", lambda x, _z: gradient * x)]
    for riser in risers:
        tread = riser / gradient
        rows.append(
            (
                f"terraced: {riser:.1f} m risers every {tread:.0f} m",
                (lambda r=riser, tr=tread: lambda x, _z: r * np.floor(x / tr))(),
            )
        )
    for label, surface in rows:
        stats = analyse(synthetic_grid(surface), dtm_cell_m=30.0)
        print(
            f"  {label:44} {stats.get('local_roughness_m', float('nan')):8.3f} m "
            f"{stats.get('local_roughness_p90_m', float('nan')):7.2f}"
        )
    print()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--source",
        type=Path,
        default=None,
        help="P4 parquet, or an exported viewer payload (.json)",
    )
    parser.add_argument(
        "--dtm-cell-m",
        type=float,
        default=30.0,
        help="native DTM resolution; FABDEM and GLO-30 are both 30 m",
    )
    parser.add_argument(
        "--write-registry",
        action="store_true",
        help="store the measurements under p4.* in the metrics registry",
    )
    parser.add_argument(
        "--calibrate",
        action="store_true",
        help="print the roughness of synthetic terraces of known height",
    )
    args = parser.parse_args()

    if args.calibrate:
        calibrate()

    cfg = load_config()
    buildings = load_buildings(cfg, args.source)
    districts = sorted({b["district"] for b in buildings})

    print(
        f"{len(buildings)} buildings against a {args.dtm_cell_m:.0f} m DTM "
        f"({cfg.get('terrain.dtm_research')})\n"
    )

    results = {}
    for name in [*districts, "all"]:
        group = buildings if name == "all" else [b for b in buildings if b["district"] == name]
        stats = analyse(group, args.dtm_cell_m)
        results[name] = stats

        print(f"{name}")
        print(
            f"   {stats['n_buildings']:5} buildings over "
            f"{stats['dtm_pixels_covered']:4} DTM pixels "
            f"({stats['buildings_per_dtm_pixel']:.1f} per pixel)"
        )
        print(
            f"   relief {stats['z_base_min']:.1f} -> {stats['z_base_max']:.1f} m "
            f"({stats['relief_m']:.0f} m)"
        )
        if "neighbour_step_observed_m" in stats:
            print(
                f"   regional gradient {stats['regional_gradient_pct']:.1f}% "
                f"({stats['regional_gradient_deg']:.1f} deg), "
                f"RMS about the regional plane {stats['plane_rms_residual_m']:.2f} m"
            )
            print(
                f"   neighbours {stats['neighbour_separation_m']:.1f} m apart, "
                f"median step {stats['neighbour_step_observed_m']:.2f} m, "
                f"{stats['terrace_step_share'] * 100:.1f}% step > {TERRACE_STEP_M:.0f} m"
            )
            if "local_roughness_m" in stats:
                print(
                    f"   DETRENDED LOCAL ROUGHNESS "
                    f"{stats['local_roughness_m']:.3f} m "
                    f"(p90 {stats['local_roughness_p90_m']:.2f} m) "
                    f"-- 0 means locally planar"
                )
        print()

    if args.write_registry:
        written = 0
        for name, stats in results.items():
            for key, value in stats.items():
                registry.put(
                    cfg,
                    f"p4.{name}.{key}",
                    round(float(value), 3),
                    PHASE,
                    note=f"terrain resolution audit against a {args.dtm_cell_m:.0f} m DTM",
                )
                written += 1
        print(f"-> {written} keys written to the metrics registry")
    else:
        print("(re-run with --write-registry to store these)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
