"""Generate the WebGL-independent 2.5D Canvas viewer for ALGER-3D.

Pure HTML5 2D Canvas: no WebGL, no hardware acceleration, no workers. It runs on
any browser, which is the point — the model has to be inspectable anywhere.

The rendering itself lives in :mod:`viewer_template`, shared with
``tests/test_viewer.py`` so the HTML that ships is the HTML that is tested.
This module's job is to get the data into the shape the renderer wants.
"""

from __future__ import annotations

import json
import math
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import viewer_template

# Sun used for the exported still. Mid-June late afternoon: the sun is in the
# west-north-west, so it rakes across the Casbah's north-south alleys and the
# Telemly slope instead of flattening them from overhead.
DAY_OF_YEAR = 166
HOUR_LOCAL = 16.0


def build_canvas_25d():
    repo_root = Path(__file__).resolve().parent.parent
    gpkg_path = repo_root / "gis" / "ALGER3D_Showcase.gpkg"
    geojson_path = repo_root / "data" / "03_outputs" / "web" / "buildings.geojson"
    out_html_path = repo_root / "gis" / "alger3d_canvas_25d.html"

    # 1. Load attributes
    con = sqlite3.connect(gpkg_path)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur.execute("""
        SELECT bid, area_m2, compactness, shared_wall_ratio, w_gap, district,
               z_base, z_roof, ground_range, slope_deg, h_ob25d, h_gba, h_glo_nd,
               h_ens, h_sd, n_src, render_h, roof_hex, dh_2016_2023, flag_growth
        FROM alger3d_buildings
    """)
    attr_map = {row["bid"]: dict(row) for row in cur.fetchall()}
    con.close()

    # 2. Load GeoJSON
    gj = json.loads(geojson_path.read_text(encoding="utf-8"))

    c_lng = 3.055666
    c_lat = 36.783172
    m_per_deg_lat = 110980.0
    m_per_deg_lng = 111320.0 * math.cos(math.radians(c_lat))

    all_z_base = [
        attr_map[feat["properties"]["bid"]]["z_base"]
        for feat in gj["features"]
        if feat["properties"].get("bid") in attr_map
        and attr_map[feat["properties"]["bid"]].get("z_base") is not None
    ]
    z_min_base = min(all_z_base) if all_z_base else 0.0

    buildings = []

    for feat in gj["features"]:
        bid = feat["properties"].get("bid")
        if not bid or bid not in attr_map:
            continue
        attrs = attr_map[bid]
        geom = feat["geometry"]
        coords = geom["coordinates"]

        if geom["type"] == "Polygon":
            exterior = coords[0]
            interiors = coords[1:]
        elif geom["type"] == "MultiPolygon":
            exterior = coords[0][0]
            interiors = coords[0][1:]
        else:
            continue

        pts = []
        for lon, lat in exterior:
            x = (lon - c_lng) * m_per_deg_lng
            z = -(lat - c_lat) * m_per_deg_lat  # North is -Z
            pts.append([round(x, 1), round(z, 1)])

        holes = []
        for hole_ring in interiors:
            h_pts = []
            for lon, lat in hole_ring:
                hx = (lon - c_lng) * m_per_deg_lng
                hz = -(lat - c_lat) * m_per_deg_lat
                h_pts.append([round(hx, 1), round(hz, 1)])
            if len(h_pts) >= 3:
                holes.append(h_pts)

        # Centroid for depth sorting
        cx = sum(p[0] for p in pts) / len(pts)
        cz = sum(p[1] for p in pts) / len(pts)

        h = float(attrs.get("render_h") or attrs.get("h_ens") or 10.0)
        z_base = float(attrs.get("z_base") or 0.0)
        y_ground = z_base - z_min_base

        buildings.append(
            {
                "bid": bid,
                "district": attrs.get("district") or "algiers",
                "pts": pts,
                "holes": holes,
                "cx": round(cx, 1),
                "cz": round(cz, 1),
                "h": round(h, 1),
                "h_ens": round(float(attrs.get("h_ens") or h), 1),
                "h_sd": round(float(attrs["h_sd"]), 1) if attrs.get("h_sd") is not None else None,
                "y": round(y_ground, 1),
                "z_roof": round(float(attrs.get("z_roof") or (z_base + h)), 1),
                "z_base": round(z_base, 1),
                "slope": round(float(attrs.get("slope_deg") or 0), 1),
                "roof_hex": attrs.get("roof_hex") or "#c4b5a0",
                "shared": round(float(attrs.get("shared_wall_ratio") or 0), 2),
                "w_gap": round(float(attrs.get("w_gap") or 0), 1),
                "area": round(float(attrs.get("area_m2") or 0), 1),
                "dh": round(float(attrs["dh_2016_2023"]), 1)
                if attrs.get("dh_2016_2023") is not None
                else None,
                "growth": int(attrs.get("flag_growth") or 0),
            }
        )

    # ------------------------------------------------------------------
    # Terrain
    #
    # Buildings alone float in a void, which hides the one thing this transect
    # is about: 150 m of relief between Bab El Oued at the shore and Telemly on
    # the ridge. Sample the same DTM the heights were derived from, so the
    # ground under a building agrees with its own z_base.
    # ------------------------------------------------------------------
    dtm_path = repo_root / "data" / "01_interim" / "dtm_fabdem.tif"
    s2_path = repo_root / "data" / "01_interim" / "s2_composite.tif"
    terrain = viewer_template.terrain_from_dtm(
        dtm_path, buildings, origin_lon=c_lng, origin_lat=c_lat, s2_path=s2_path
    )

    html_content = viewer_template.render_html(
        buildings,
        terrain,
        day_of_year=DAY_OF_YEAR,
        hour_local=HOUR_LOCAL,
        title="ALGER-3D &mdash; Bab El Oued &rarr; Casbah &rarr; Telemly",
        subtitle="Geometry is LoD1 as modelled: flat roofs, no invented detail.",
    )

    out_html_path.write_text(html_content, encoding="utf-8")
    az, el = viewer_template.solar_position(DAY_OF_YEAR, HOUR_LOCAL)
    print(f"-> {out_html_path.relative_to(repo_root)}")
    print(f"   {len(buildings)} buildings, {out_html_path.stat().st_size / 1024:.0f} KB")
    print(
        f"   sun: azimuth {az:.0f} deg, elevation {el:.0f} deg "
        f"(day {DAY_OF_YEAR}, {HOUR_LOCAL:.0f}:00 local)"
    )
    return out_html_path


if __name__ == "__main__":
    build_canvas_25d()
