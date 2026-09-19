#!/usr/bin/env python3
"""Validate modelled roof elevations and FABDEM DTM against ICESat-2 ATL03 photons.

Follows ticket R-005:
1. Converts ellipsoidal photon heights (h_ell) to EGM2008 orthometric elevations (z).
2. Compares roof photons over eroded cores against modelled roof elevations.
3. Quantifies ground photon errors against FABDEM DTM across slope classes.
4. Registers metrics in metrics_registry.json.
"""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio

from alger3d.aoi import load_aoi
from alger3d.config import load_config
from alger3d.heights import robust_core
from alger3d.icesat2 import ground_photons_near, photons_to_egm08, read_atl03, roof_elevations
from alger3d.registry import put

PHASE = "p6"
ROOT = Path(__file__).resolve().parent.parent

MATCHING_GRANULES = [
    "ATL03_20181117014609_07550106_007_01.h5",
    "ATL03_20181122132152_08390102_007_01.h5",
    "ATL03_20200219154047_08390602_007_01.h5",
    "ATL03_20200819070022_08390802_007_01.h5",
    "ATL03_20230509194252_07551906_007_01.h5",
    "ATL03_20230814025752_08392002_007_01.h5",
    "ATL03_20240211181656_08392202_007_01.h5",
    "ATL03_20251103001804_07552906_007_01.h5",
]


def load_all_aoi_photons(cfg) -> pd.DataFrame:
    aoi = load_aoi(cfg, crs="EPSG:4326")
    minx, miny, maxx, maxy = aoi.geometry.iloc[0].bounds
    frames = []

    print(f"Reading {len(MATCHING_GRANULES)} ATL03 granules in AOI bounds...")
    for name in MATCHING_GRANULES:
        path = ROOT / "data/00_raw/icesat2" / name
        if not path.exists():
            continue
        df = read_atl03(path, min_confidence=4)
        if df.empty:
            continue
        sub = df[
            (df["lon"] >= minx) & (df["lon"] <= maxx) & (df["lat"] >= miny) & (df["lat"] <= maxy)
        ]
        if not sub.empty:
            sub = sub.copy()
            sub["granule"] = name
            frames.append(sub)
            print(f"  + {name}: {len(sub)} high-confidence photons in AOI")

    if not frames:
        raise RuntimeError("No photons found in AOI bounds!")

    all_ph = pd.concat(frames, ignore_index=True)
    print(f"Total photons in AOI: {len(all_ph)}")
    return all_ph


def main():
    cfg = load_config()

    # 1. Load photons and convert to EGM2008 orthometric datum
    print("-> Step 1: Converting photons to EGM2008 orthometric datum...")
    raw_df = load_all_aoi_photons(cfg)
    ph_egm08 = photons_to_egm08(raw_df, ell_col="h_ell", out_col="z")
    print(
        f"   Converted {len(ph_egm08)} photons to EGM2008. Sample z mean: {ph_egm08['z'].mean():.2f} m"
    )

    # Reproject photons to project metric CRS (EPSG:32631)
    gdf_ph = gpd.GeoDataFrame(
        ph_egm08,
        geometry=gpd.points_from_xy(ph_egm08["lon"], ph_egm08["lat"], crs="EPSG:4326"),
    ).to_crs("EPSG:32631")

    # 2. Load buildings and eroded cores
    print("-> Step 2: Extracting roof photons over eroded cores...")
    bld_path = ROOT / "data/02_processed/buildings_enriched_research.parquet"
    gdf_bld = gpd.read_parquet(bld_path)
    if "bid" not in gdf_bld.columns:
        gdf_bld["bid"] = gdf_bld["id"]

    erode_m = float(cfg.get("heights.erosion_m", 1.5))
    min_core_area = float(cfg.get("heights.min_core_area_m2", 15.0))
    cores = robust_core(gdf_bld, erode_m=erode_m, min_core_area_m2=min_core_area)

    # Compute roof elevations
    df_roofs = roof_elevations(gdf_ph, cores, id_col="bid", z_col="z", quantile=0.9, min_photons=3)
    valid_roofs = df_roofs.dropna(subset=["z_roof_is2"])
    print(f"   Found {len(valid_roofs)} buildings with >= 3 high-confidence roof photons")

    # Merge with modelled roof elevations
    gdf_bld_val = gdf_bld.merge(valid_roofs, on="bid", how="inner")
    if "z_roof_modelled" not in gdf_bld_val.columns:
        gdf_bld_val["z_roof_modelled"] = gdf_bld_val["z_base"] + gdf_bld_val["h_ens"]

    roof_err = (gdf_bld_val["z_roof_modelled"] - gdf_bld_val["z_roof_is2"]).dropna()
    roof_mae = float(np.abs(roof_err).mean())
    roof_rmse = float(np.sqrt((roof_err**2).mean()))
    roof_bias = float(roof_err.mean())
    n_roof = len(roof_err)

    print(
        f"   [Roof Validation] n={n_roof}, MAE={roof_mae:.2f} m, RMSE={roof_rmse:.2f} m, Bias={roof_bias:.2f} m"
    )

    # 3. Ground photon validation against FABDEM DTM across slopes
    print("-> Step 3: Validating ground photons against FABDEM DTM...")
    ground_ph = ground_photons_near(gdf_ph, gdf_bld, max_distance_m=20.0)
    print(f"   Found {len(ground_ph)} ground photons near buildings (<= 20 m)")

    # Sample FABDEM DTM
    dtm_path = ROOT / "data/01_interim/dtm_fabdem.tif"
    coords = [(p.x, p.y) for p in ground_ph.geometry]

    with rasterio.open(dtm_path) as dtm_src:
        dtm_vals = np.array([val[0] for val in dtm_src.sample(coords)], dtype=float)

    ground_ph = ground_ph.copy()
    ground_ph["z_dtm"] = dtm_vals
    valid_ground = ground_ph[(ground_ph["z_dtm"] > -9000) & (ground_ph["z_dtm"].notna())].copy()
    valid_ground["err"] = valid_ground["z_dtm"] - valid_ground["z"]

    # Slope association from nearest building
    nearest_bld = gpd.sjoin_nearest(
        valid_ground, gdf_bld[["slope_deg", "district", "geometry"]], how="inner"
    )
    nearest_bld = nearest_bld.loc[~nearest_bld.index.duplicated(keep="first")]

    g_mae = float(np.abs(nearest_bld["err"]).mean())
    g_rmse = float(np.sqrt((nearest_bld["err"] ** 2).mean()))
    g_bias = float(nearest_bld["err"].mean())
    n_ground = len(nearest_bld)

    steep_mask = nearest_bld["slope_deg"] > 15.0
    g_mae_steep = float(np.abs(nearest_bld.loc[steep_mask, "err"]).mean())
    g_mae_mild = float(np.abs(nearest_bld.loc[~steep_mask, "err"]).mean())

    print(
        f"   [Ground DTM Validation] n={n_ground}, MAE={g_mae:.2f} m, RMSE={g_rmse:.2f} m, Bias={g_bias:.2f} m"
    )
    print(
        f"   [Slope Stratification] Mild (<=15 deg) MAE={g_mae_mild:.2f} m | Steep (>15 deg) MAE={g_mae_steep:.2f} m"
    )

    # 4. Save validation table
    out_table = ROOT / "data/03_outputs/tables/icesat2_validation.csv"
    out_table.parent.mkdir(parents=True, exist_ok=True)
    summary_df = pd.DataFrame(
        [
            {
                "target": "roof_elevation",
                "n": n_roof,
                "mae": roof_mae,
                "rmse": roof_rmse,
                "bias": roof_bias,
            },
            {
                "target": "dtm_ground_overall",
                "n": n_ground,
                "mae": g_mae,
                "rmse": g_rmse,
                "bias": g_bias,
            },
            {
                "target": "dtm_ground_slope_le15",
                "n": int((~steep_mask).sum()),
                "mae": g_mae_mild,
                "rmse": float(np.sqrt((nearest_bld.loc[~steep_mask, "err"] ** 2).mean())),
                "bias": float(nearest_bld.loc[~steep_mask, "err"].mean()),
            },
            {
                "target": "dtm_ground_slope_gt15",
                "n": int(steep_mask.sum()),
                "mae": g_mae_steep,
                "rmse": float(np.sqrt((nearest_bld.loc[steep_mask, "err"] ** 2).mean())),
                "bias": float(nearest_bld.loc[steep_mask, "err"].mean()),
            },
        ]
    )
    summary_df.to_csv(out_table, index=False)
    print(f"   Saved {out_table}")

    # 5. Register in metrics registry
    put(cfg, "p6.icesat2.n_photons_aoi", len(gdf_ph), PHASE)
    put(cfg, "p6.icesat2.roof.n", n_roof, PHASE)
    put(cfg, "p6.icesat2.roof.mae", round(roof_mae, 2), PHASE)
    put(cfg, "p6.icesat2.roof.rmse", round(roof_rmse, 2), PHASE)
    put(cfg, "p6.icesat2.roof.bias", round(roof_bias, 2), PHASE)
    put(cfg, "p6.icesat2.ground.n", n_ground, PHASE)
    put(cfg, "p6.icesat2.ground.mae", round(g_mae, 2), PHASE)
    put(cfg, "p6.icesat2.ground.rmse", round(g_rmse, 2), PHASE)
    put(cfg, "p6.icesat2.ground.bias", round(g_bias, 2), PHASE)
    put(cfg, "p6.icesat2.ground.slope_gt15_mae", round(g_mae_steep, 2), PHASE)
    put(cfg, "p6.icesat2.ground.slope_le15_mae", round(g_mae_mild, 2), PHASE)
    print("   [OK] Metrics registered successfully.")


if __name__ == "__main__":
    main()
