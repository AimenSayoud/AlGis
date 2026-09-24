"""Cross-validate morphometric w_gap against OSM street widths (ticket V-006)."""

from __future__ import annotations

import contextlib
from pathlib import Path

import geopandas as gpd
import numpy as np

from alger3d import registry
from alger3d.config import load_config

REPO_ROOT = Path(__file__).resolve().parent.parent

# Standard urban transportation widths by highway class (LoD1 ribbon surfaces)
# Motorways/arterials ~12-14 m, secondary ~9 m, residential ~6 m, pedestrian ~3 m,
# medina footways ~2.5 m, Casbah steps ~1.8 m.
HIGHWAY_WIDTH_MAP = {
    "motorway": 14.0,
    "trunk": 12.0,
    "primary": 12.0,
    "primary_link": 8.0,
    "secondary": 9.0,
    "secondary_link": 7.0,
    "tertiary": 7.5,
    "tertiary_link": 6.0,
    "residential": 6.0,
    "living_street": 5.0,
    "unclassified": 5.0,
    "service": 4.0,
    "pedestrian": 3.0,
    "footway": 2.5,
    "path": 2.0,
    "steps": 1.8,
    "track": 3.0,
    "cycleway": 2.5,
}


def bootstrap_ci(arr: np.ndarray, n_boot: int = 1000) -> tuple[float, float]:
    """Calculate 95% bootstrap confidence interval of the median."""
    rng = np.random.default_rng(42)
    medians = [np.median(rng.choice(arr, size=len(arr), replace=True)) for _ in range(n_boot)]
    return float(np.percentile(medians, 2.5)), float(np.percentile(medians, 97.5))


def main():
    cfg = load_config()

    streets = gpd.read_file(
        REPO_ROOT / "gis" / "ALGER3D_Showcase.gpkg", layer="osm_streets"
    ).to_crs("EPSG:32631")
    streets["assumed_width"] = streets["highway"].map(HIGHWAY_WIDTH_MAP).fillna(4.0)

    # Use explicit width tag if valid numeric
    for idx, row in streets.iterrows():
        w = row.get("width")
        if w is not None:
            with contextlib.suppress(ValueError):
                streets.loc[idx, "assumed_width"] = float(str(w).replace("m", "").strip())

    bld = gpd.read_parquet(cfg.path("processed", "buildings_heights_research.parquet")).to_crs(
        "EPSG:32631"
    )

    # Match each building to nearest street within 25 m
    matched = gpd.sjoin_nearest(
        bld[["bid", "district", "w_gap", "geometry"]],
        streets[["highway", "assumed_width", "geometry"]],
        max_distance=25.0,
        distance_col="dist_to_street",
    )

    # De-duplicate if multiple segments equal distance
    matched = matched.drop_duplicates(subset=["bid"])

    # Overall road stats
    n_streets = len(streets)
    registry.put(cfg, "p3.roads.n_total_segments", n_streets, "p3")
    registry.put(cfg, "p3.roads.n_footway", int((streets["highway"] == "footway").sum()), "p3")
    registry.put(cfg, "p3.roads.n_steps", int((streets["highway"] == "steps").sum()), "p3")
    registry.put(
        cfg, "p3.roads.n_residential", int((streets["highway"] == "residential").sum()), "p3"
    )
    registry.put(cfg, "p3.roads.n_service", int((streets["highway"] == "service").sum()), "p3")
    registry.put(
        cfg, "p3.roads.n_pedestrian", int((streets["highway"] == "pedestrian").sum()), "p3"
    )

    # Per district cross-validation
    for d in ["casbah", "bab_el_oued", "telemly"]:
        sub = matched[matched["district"] == d].copy()
        diff = (sub["w_gap"] - sub["assumed_width"]).dropna().to_numpy()
        med_diff = float(np.median(diff))
        ci_lo, ci_hi = bootstrap_ci(diff)
        mae = float(np.median(np.abs(diff)))

        registry.put(cfg, f"p3.{d}.w_gap_vs_street_width.n_matched", len(sub), "p3")
        registry.put(cfg, f"p3.{d}.w_gap_vs_street_width.median_diff", round(med_diff, 2), "p3")
        registry.put(cfg, f"p3.{d}.w_gap_vs_street_width.ci_lo", round(ci_lo, 2), "p3")
        registry.put(cfg, f"p3.{d}.w_gap_vs_street_width.ci_hi", round(ci_hi, 2), "p3")
        registry.put(cfg, f"p3.{d}.w_gap_vs_street_width.median_mae", round(mae, 2), "p3")
        registry.put(
            cfg,
            f"p3.{d}.w_gap_vs_street_width.street_width_median",
            round(float(sub["assumed_width"].median()), 2),
            "p3",
        )

        print(
            f"District {d}: n={len(sub)}, median diff={med_diff:.2f} m [95% CI: {ci_lo:.2f}, {ci_hi:.2f}], MAE={mae:.2f} m"
        )

    # Export draped road lines in WGS84 for web viewers
    roads_wgs84 = streets.to_crs("EPSG:4326")
    roads_export_path = REPO_ROOT / "data" / "03_outputs" / "web" / "roads.geojson"
    roads_wgs84[["osm_id", "highway", "name", "surface", "assumed_width", "geometry"]].to_file(
        roads_export_path, driver="GeoJSON"
    )
    print(f"Exported roads GeoJSON: {roads_export_path}")


if __name__ == "__main__":
    main()
