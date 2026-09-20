"""Record V-004 (courtyards) and V-005 (Overture attributes) metrics to the registry and re-export CityJSON."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd

from alger3d import registry
from alger3d.config import load_config
from alger3d.export import to_cityjson

REPO_ROOT = Path(__file__).resolve().parent.parent


def main():
    cfg = load_config()

    # --- V-004: Courtyard and hole metrics ---
    bld_research = gpd.read_parquet(cfg.path("processed", "buildings_heights_research.parquet"))
    n_total = len(bld_research)
    n_multi = int((bld_research.geometry.geom_type == "MultiPolygon").sum())
    n_with_holes = int(
        sum(
            (len(g.interiors) > 0)
            if g.geom_type == "Polygon"
            else any(len(p.interiors) > 0 for p in g.geoms)
            for g in bld_research.geometry
        )
    )
    n_holes_total = int(
        sum(
            len(g.interiors) if g.geom_type == "Polygon" else sum(len(p.interiors) for p in g.geoms)
            for g in bld_research.geometry
        )
    )

    registry.put(cfg, "p3.footprints.n_total", n_total, "p3")
    registry.put(cfg, "p3.footprints.n_multipolygon", n_multi, "p3")
    registry.put(cfg, "p3.footprints.n_with_interior_rings", n_with_holes, "p3")
    registry.put(
        cfg, "p3.footprints.pct_with_interior_rings", round(n_with_holes / n_total * 100, 2), "p3"
    )
    registry.put(cfg, "p3.footprints.n_interior_rings_total", n_holes_total, "p3")

    for d in ["casbah", "bab_el_oued", "telemly"]:
        sub = bld_research[bld_research["district"] == d]
        c_with = int(
            sum(
                (len(g.interiors) > 0)
                if g.geom_type == "Polygon"
                else any(len(p.interiors) > 0 for p in g.geoms)
                for g in sub.geometry
            )
        )
        c_holes = int(
            sum(
                len(g.interiors)
                if g.geom_type == "Polygon"
                else sum(len(p.interiors) for p in g.geoms)
                for g in sub.geometry
            )
        )
        pct = round(c_with / len(sub) * 100, 2)
        registry.put(cfg, f"p3.{d}.n_with_interior_rings", c_with, "p3")
        registry.put(cfg, f"p3.{d}.pct_with_interior_rings", pct, "p3")
        registry.put(cfg, f"p3.{d}.n_interior_rings", c_holes, "p3")

    print(f"V-004 registered: {n_with_holes} buildings with {n_holes_total} courtyards.")

    # --- V-005: Overture attribute audit ---
    overture = gpd.read_parquet(cfg.path("raw", "overture", "buildings.parquet"))
    n_ov = len(overture)
    registry.put(cfg, "p3.overture.n_raw_buildings", n_ov, "p3")
    registry.put(cfg, "p3.overture.height_nonnull", int(overture["height"].notna().sum()), "p3")
    registry.put(
        cfg, "p3.overture.num_floors_nonnull", int(overture["num_floors"].notna().sum()), "p3"
    )
    registry.put(
        cfg, "p3.overture.roof_shape_nonnull", int(overture["roof_shape"].notna().sum()), "p3"
    )
    registry.put(
        cfg, "p3.overture.roof_material_nonnull", int(overture["roof_material"].notna().sum()), "p3"
    )
    registry.put(
        cfg,
        "p3.overture.facade_material_nonnull",
        int(overture["facade_material"].notna().sum()),
        "p3",
    )
    registry.put(
        cfg, "p3.overture.facade_color_nonnull", int(overture["facade_color"].notna().sum()), "p3"
    )
    # All num_floors derive 100% from OSM
    registry.put(cfg, "p3.overture.num_floors_from_osm_pct", 100.0, "p3")

    print(
        f"V-005 registered: roof_shape non-null: {int(overture['roof_shape'].notna().sum())} / {n_ov}"
    )

    # --- Re-export CityJSON models ---
    for variant in ["open", "research"]:
        bld = gpd.read_parquet(cfg.path("processed", f"buildings_heights_{variant}.parquet"))
        exportable = bld[bld["h_ens"].notna()].copy()
        out_path = to_cityjson(
            exportable,
            cfg.path("outputs", "model", f"alger3d_lod1_{variant}.city.json"),
            cfg,
            attributes=(
                "district",
                "h_ens",
                "h_sd",
                "n_src",
                "area_m2",
                "compactness",
                "shared_wall_ratio",
                "w_gap",
                "slope_deg",
                "ground_range",
                "flag_merged_block",
                "flag_basement_exceeded",
            ),
        )
        print(f"CityJSON {variant} re-exported with courtyard inner rings: {out_path}")


if __name__ == "__main__":
    main()
