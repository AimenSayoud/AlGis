"""Shared renderer for the ALGER-3D 2.5D viewer.

Kept separate from the exporter so that the HTML which ships is the same HTML that
`tests/test_viewer.py` renders headlessly and checks. The exporter supplies real
data; the test supplies a fixture; both go through :func:`render_html`.

What this renderer does and does not do
---------------------------------------
It changes only how the model is *lit*. Every surface drawn comes from the LoD1
model (footprint, ``z_base``, ``z_roof``) or from the terrain model. No geometry is
invented: there are no pitched roofs, no parapets, no facade detail, because none of
those are in the data. Realism here is lighting, terrain and atmosphere, not
fabricated form.

The lighting is physically grounded where it can be:

* the sun is at its true position for Algiers on the chosen day and hour;
* walls are Lambertian against that sun, using each face's real normal;
* alley darkening comes from a canyon sky-view factor computed from each building's
  own measured ``w_gap`` and ``shared_wall_ratio``;
* cast shadows are the footprint projected along the real sun vector.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.interpolate import griddata

__all__ = ["build_terrain", "render_html", "solar_position", "terrain_from_dtm"]

#: Printed in the viewer when the ground was reconstructed rather than sampled.
TERRAIN_FALLBACK_LABEL = "interpolated from building base elevations (no DTM raster)"

# --- solar position --------------------------------------------------------
ALGIERS_LAT = 36.7538
ALGIERS_LON = 3.0588
ALGIERS_TZ = 1.0  # UTC+1, no DST in Algeria since 1981


def solar_position(
    day_of_year: int,
    hour_local: float,
    lat_deg: float = ALGIERS_LAT,
    lon_deg: float = ALGIERS_LON,
    tz_hours: float = ALGIERS_TZ,
) -> tuple[float, float]:
    """Return (azimuth_deg_clockwise_from_north, elevation_deg)."""
    gamma = 2 * math.pi / 365.0 * (day_of_year - 1 + (hour_local - 12) / 24.0)

    # Equation of time, minutes
    eqtime = 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma)
        - 0.040849 * math.sin(2 * gamma)
    )
    decl = (
        0.006918
        - 0.399912 * math.cos(gamma)
        + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma)
        + 0.000907 * math.sin(2 * gamma)
        - 0.002697 * math.cos(3 * gamma)
        + 0.00148 * math.sin(3 * gamma)
    )

    time_offset = eqtime + 4 * lon_deg - 60 * tz_hours
    true_solar_time = hour_local * 60 + time_offset
    hour_angle = math.radians(true_solar_time / 4.0 - 180.0)

    lat = math.radians(lat_deg)
    cos_zenith = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(
        hour_angle
    )
    cos_zenith = max(-1.0, min(1.0, cos_zenith))
    zenith = math.acos(cos_zenith)
    elevation = 90.0 - math.degrees(zenith)

    sin_z = math.sin(zenith)
    if abs(sin_z) < 1e-6:
        azimuth = 180.0
    else:
        cos_az = (math.sin(decl) - math.sin(lat) * cos_zenith) / (math.cos(lat) * sin_z)
        cos_az = max(-1.0, min(1.0, cos_az))
        azimuth = math.degrees(math.acos(cos_az))
        if hour_angle > 0:
            azimuth = 360.0 - azimuth
    return azimuth, elevation


# --- terrain ---------------------------------------------------------------
def build_terrain(buildings, cell_m=18.0, pad_m=90.0, mask_m=150.0):
    pts = np.array([[b["cx"], b["cz"]] for b in buildings], dtype=float)
    z = np.array([b["y"] for b in buildings], dtype=float)

    x0, x1 = pts[:, 0].min() - pad_m, pts[:, 0].max() + pad_m
    z0, z1 = pts[:, 1].min() - pad_m, pts[:, 1].max() + pad_m
    nx = int(np.ceil((x1 - x0) / cell_m)) + 1
    nz = int(np.ceil((z1 - z0) / cell_m)) + 1

    gx, gz = np.meshgrid(x0 + np.arange(nx) * cell_m, z0 + np.arange(nz) * cell_m)
    grid = griddata(pts, z, (gx, gz), method="linear")
    nearest = griddata(pts, z, (gx, gz), method="nearest")
    grid = np.where(np.isfinite(grid), grid, nearest)

    # Light smoothing: building bases are a noisy sample of the ground, and the
    # visible artefact of not smoothing is a terrain that ripples between footprints.
    k = np.array([[1, 2, 1], [2, 4, 2], [1, 2, 1]], dtype=float)
    k /= k.sum()
    padded = np.pad(grid, 1, mode="edge")
    smooth = sum(k[i, j] * padded[i : i + nz, j : j + nx] for i in range(3) for j in range(3))
    # Cells far from any footprint are pure extrapolation. Interpolating a terrain
    # from building bases says nothing about ground nobody built on, and drawing it
    # anyway produced a convincing-looking ridge that is not in the DTM. Mask them.
    from scipy.spatial import cKDTree

    dist, _ = cKDTree(pts).query(np.c_[gx.ravel(), gz.ravel()])
    keep = dist <= mask_m

    return {
        "x0": round(float(x0), 1),
        "z0": round(float(z0), 1),
        "cell": cell_m,
        "nx": nx,
        "nz": nz,
        "h": [round(float(v), 1) for v in smooth.ravel()],
        "source": TERRAIN_FALLBACK_LABEL,
        "mask": [int(v) for v in keep],
        # Fade the last few cells so the surface does not end on a hard cliff edge.
        "fade": [round(float(min(1.0, max(0.0, (mask_m - d) / 55.0))), 2) for d in dist],
    }


def terrain_from_dtm(
    dtm_path,
    buildings,
    cell_m=18.0,
    pad_m=90.0,
    mask_m=150.0,
    origin_lon=None,
    origin_lat=None,
    s2_path=None,
):
    """Sample a real DTM onto the viewer's local metric grid.

    Preferred over :func:`build_terrain`: interpolating ground from building bases
    is a reconstruction, whereas this is the terrain model the heights were derived
    from, so the ground under a building matches its own ``z_base``.

    Falls back to :func:`build_terrain` when the raster is unavailable, and says so.
    Optionally samples ``s2_path`` to tint open ground cells with their real tone.
    """
    try:
        import rioxarray  # noqa: F401
        import xarray as xr
        from pyproj import Transformer
    except ImportError:
        print("   ! rioxarray/pyproj unavailable; interpolating terrain from z_base")
        return build_terrain(buildings, cell_m, pad_m, mask_m)

    path = Path(dtm_path)
    if not path.exists():
        print(f"   ! {path.name} not found; interpolating terrain from z_base")
        return build_terrain(buildings, cell_m, pad_m, mask_m)

    grid = build_terrain(buildings, cell_m, pad_m, mask_m)

    da = xr.open_dataarray(path, engine="rasterio", mask_and_scale=True)
    if "band" in da.dims:
        da = da.squeeze("band", drop=True)

    m_per_deg_lat = 110980.0
    m_per_deg_lng = 111320.0 * math.cos(math.radians(origin_lat))
    to_raster = Transformer.from_crs("EPSG:4326", da.rio.crs, always_xy=True)

    xs, zs = [], []
    for iz in range(grid["nz"]):
        for ix in range(grid["nx"]):
            xs.append(grid["x0"] + ix * cell_m)
            zs.append(grid["z0"] + iz * cell_m)
    lon = np.asarray(xs) / m_per_deg_lng + origin_lon
    lat = -np.asarray(zs) / m_per_deg_lat + origin_lat  # viewer north is -Z
    rx, ry = to_raster.transform(lon, lat)

    sampled = da.interp(
        x=xr.DataArray(rx, dims="p"),
        y=xr.DataArray(ry, dims="p"),
        method="linear",
        kwargs={"fill_value": np.nan},
    ).values.astype(float)

    # Express the DTM in the viewer's datum: elevations relative to the lowest
    # building base, which is what `y` already uses.
    base_offset = min(b["z_base"] - b["y"] for b in buildings)
    sampled = sampled - base_offset

    fallback = np.asarray(grid["h"], dtype=float)
    merged = np.where(np.isfinite(sampled), sampled, fallback)
    grid["h"] = [round(float(v), 1) for v in merged]
    grid["source"] = f"DTM {path.name}"
    print(
        f"   terrain sampled from {path.name}: "
        f"{int(np.isfinite(sampled).sum())}/{sampled.size} cells from raster"
    )

    if s2_path is not None and Path(s2_path).exists():
        try:
            da_s2 = xr.open_dataarray(s2_path, engine="rasterio", mask_and_scale=True)
            to_s2 = Transformer.from_crs("EPSG:4326", da_s2.rio.crs, always_xy=True)
            s2_x, s2_y = to_s2.transform(lon, lat)
            sampled_s2 = da_s2.interp(
                x=xr.DataArray(s2_x, dims="p"),
                y=xr.DataArray(s2_y, dims="p"),
                method="linear",
                kwargs={"fill_value": np.nan},
            ).values
            p98 = np.nanpercentile(da_s2.values, 98) if np.isfinite(da_s2.values).any() else 3400.0
            scaled_s2 = np.clip(sampled_s2 / p98 * 255.0, 0, 255)
            rgb = []
            for i in range(scaled_s2.shape[1]):
                r, g, b = scaled_s2[0, i], scaled_s2[1, i], scaled_s2[2, i]
                if np.isfinite(r) and np.isfinite(g) and np.isfinite(b):
                    rgb.append([round(r), round(g), round(b)])
                else:
                    rgb.append([132, 122, 101])
            grid["rgb"] = rgb
            grid["source"] += f" + 10 m Sentinel-2 tone ({Path(s2_path).name})"
            print(f"   terrain tone sampled from {Path(s2_path).name} (10 m Sentinel-2 composite)")
        except Exception as e:
            print(f"   ! failed to sample s2 composite: {e}")

    return grid


_RENDER_CORE = r"""
// ---------------------------------------------------------------------------
// ALGER-3D realistic 2.5D renderer.
//
// Same data, same projection, physically-grounded shading. Nothing here invents
// geometry: every surface drawn comes from the LoD1 model (footprint, z_base,
// z_roof) or from the DTM. What changed is how it is lit.
//
//   world axes:  x = east (m), z = north (m), y = up (m, EGM2008)
//   sun azimuth: degrees clockwise from north; elevation degrees above horizon
// ---------------------------------------------------------------------------

const DEG = Math.PI / 180;

// Sun direction, pointing from the ground towards the sun, in (east, up, north).
function sunVector(azimuthDeg, elevationDeg) {
  const az = azimuthDeg * DEG, el = elevationDeg * DEG;
  return {
    e: Math.sin(az) * Math.cos(el),
    u: Math.sin(el),
    n: Math.cos(az) * Math.cos(el),
  };
}

// Sky view factor for a point on a wall inside a long symmetric canyon.
//   beta = atan(H / W) is the elevation angle to the top of the opposing wall.
//   At the base  : SVF -> 0.5 * (1 - sin beta)   (opposite wall eats the sky)
//   At the top   : SVF -> 0.5                    (unobstructed half-space)
// W -> infinity gives a uniform 0.5, W -> 0 gives 0 at the base. This is an
// approximation for an infinite canyon, which is what a medina alley is; it is a
// lighting term, not a radiation budget.
function skyViewFactor(heightM, gapM, t) {
  const w = Math.max(gapM, 0.8);
  const beta = Math.atan(heightM / w);
  const svfBase = 0.5 * (1 - Math.sin(beta));
  return svfBase + (0.5 - svfBase) * t;
}

function clamp(v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); }

function hexToRgb(hex) {
  if (!hex || hex[0] !== '#') return { r: 180, g: 170, b: 155 };
  return {
    r: parseInt(hex.slice(1, 3), 16),
    g: parseInt(hex.slice(3, 5), 16),
    b: parseInt(hex.slice(5, 7), 16),
  };
}

// Soft shoulder so a bright Sentinel-2 roof rolls off instead of clipping to a
// flat white blob. 66 of the 2,544 roofs sit at or near 255 in the composite;
// without this they lose all form the moment the sun hits them.
function shoulder(x) {
  return x <= 0.78 ? x : 0.78 + (1 - Math.exp(-(x - 0.78) * 3.2)) * 0.22;
}

// Light a base colour: direct sun (Lambertian) plus sky and bounce ambient.
// Sky ambient is tinted blue, ground bounce warm, which is what actually happens
// and what makes an unlit wall read as "in shade" rather than "grey".
function light(rgb, ndotl, svf, shadow, atmos) {
  const direct = Math.max(0, ndotl) * SUN_INTENSITY * shadow;
  const skyA = AMBIENT_SKY * svf;
  const gndA = AMBIENT_GROUND * (1 - svf);

  let r = (rgb.r / 255) * (direct + skyA * 0.82 + gndA * 1.05) + direct * SUN_TINT.r / 255;
  let g = (rgb.g / 255) * (direct + skyA * 0.90 + gndA * 0.98) + direct * SUN_TINT.g / 255;
  let b = (rgb.b / 255) * (direct + skyA * 1.18 + gndA * 0.85) + direct * SUN_TINT.b / 255;

  // A surface in deep shade is never truly black: it still sees bounced light.
  r = Math.max(r, SHADE_FLOOR.r); g = Math.max(g, SHADE_FLOOR.g); b = Math.max(b, SHADE_FLOOR.b);

  r = shoulder(Math.max(0, r)); g = shoulder(Math.max(0, g)); b = shoulder(Math.max(0, b));

  // Atmospheric perspective: distant geometry drifts towards the haze colour.
  if (atmos > 0) {
    r += (HAZE.r / 255 - r) * atmos;
    g += (HAZE.g / 255 - g) * atmos;
    b += (HAZE.b / 255 - b) * atmos;
  }
  return `rgb(${clamp(r * 255, 0, 255) | 0},${clamp(g * 255, 0, 255) | 0},${clamp(b * 255, 0, 255) | 0})`;
}
"""

_HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>ALGER-3D — Realistic 2.5D</title>
<style>
  *{margin:0;padding:0;box-sizing:border-box}
  body{background:#0b0f18;font:13px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
       color:#e2e8f0;overflow:hidden}
  canvas{display:block;cursor:grab}
  canvas:active{cursor:grabbing}
  .panel{position:fixed;background:rgba(15,23,42,.88);backdrop-filter:blur(12px);
         border:1px solid rgba(148,163,184,.22);border-radius:12px;
         box-shadow:0 12px 36px rgba(0,0,0,.55)}
  #hud{top:16px;left:16px;padding:14px 18px;max-width:430px}
  #hud h1{font-size:15px;font-weight:650;color:#7dd3fc;margin-bottom:5px}
  #hud p{font-size:11.5px;color:#94a3b8;line-height:1.5}
  #hud p.prov{margin-top:9px;padding-top:8px;border-top:1px solid rgba(148,163,184,.18);
              color:#7b8ba3;font-size:11px}
  #hud p.prov b{color:#a8b7cc;font-weight:600}
  #ctl{top:16px;right:16px;padding:15px;width:288px}
  .lbl{font-size:10px;letter-spacing:.09em;text-transform:uppercase;color:#64748b;
       margin:14px 0 7px;font-weight:600}
  .lbl:first-child{margin-top:0}
  .row{display:grid;grid-template-columns:1fr 1fr;gap:6px}
  .btn{background:rgba(30,41,59,.9);border:1px solid rgba(71,85,105,.6);color:#cbd5e1;
       padding:7px 9px;border-radius:7px;cursor:pointer;font-size:11.5px;transition:.15s}
  .btn:hover{background:rgba(51,65,85,.9);border-color:#64748b}
  .btn.on{background:#0284c7;border-color:#38bdf8;color:#fff;font-weight:600}
  input[type=range]{width:100%;accent-color:#38bdf8;margin:2px 0}
  .val{font-size:11px;color:#7dd3fc;float:right;font-variant-numeric:tabular-nums}
  .sun{font-size:10.5px;color:#64748b;margin-top:5px;font-variant-numeric:tabular-nums}
  .tog{display:flex;align-items:center;gap:7px;padding:4px 0;font-size:11.5px;color:#cbd5e1;cursor:pointer}
  .tog input{accent-color:#38bdf8}
  #tip{position:fixed;bottom:14px;left:50%;transform:translateX(-50%);
       background:rgba(15,23,42,.9);padding:7px 16px;border-radius:20px;
       font-size:11px;color:#94a3b8;border:1px solid rgba(148,163,184,.2)}
  #info{bottom:14px;left:16px;padding:12px 15px;width:270px;display:none}
  #info b{color:#7dd3fc}
  #info div{font-size:11px;color:#94a3b8;line-height:1.7;font-variant-numeric:tabular-nums}
</style></head><body>
<canvas id="c"></canvas>

<div class="panel" id="hud">
  <h1>__TITLE__</h1>
  <p><b id="nb"></b> LoD1 buildings on the terrain surface. Lit by the true solar
  position for Algiers (__LAT__&deg;N, __LON__&deg;E). Walls are Lambertian against
  that sun; alley darkening is the canyon sky-view factor computed from each
  building&rsquo;s own measured street gap. __SUBTITLE__</p>
  <p class="prov">Ground: <b>__TERRAIN_SOURCE__</b>. The transect rises
  <b id="relief"></b> from the shore and the regional form is real. The
  building-scale form is not: the 30&nbsp;m DTM carries <b>3.8 Casbah buildings per
  pixel</b>, and its local roughness is the same 0.3&ndash;0.4&nbsp;m in all three
  districts despite gradients differing twofold &mdash; the signature of DEM noise
  rather than resolved terracing. ICESat-2 puts this ground at <b>6.6&nbsp;m
  MAE</b>, 9.4&nbsp;m on slopes over 15&deg;.</p>
</div>

<div class="panel" id="ctl">
  <div class="lbl">Surface colour</div>
  <div class="row">
    <button class="btn on" data-mode="real">Sentinel-2 roof</button>
    <button class="btn" data-mode="height">Height</button>
    <button class="btn" data-mode="morpho">Shared walls</button>
    <button class="btn" data-mode="slope">Slope</button>
  </div>

  <div class="lbl">Time of day <span class="val" id="hv"></span></div>
  <input type="range" id="hour" min="6" max="19" step="0.25" value="__HOUR__">
  <div class="lbl">Day of year <span class="val" id="dv"></span></div>
  <input type="range" id="day" min="1" max="365" step="1" value="__DAY__">
  <div class="sun" id="sun"></div>

  <div class="lbl">Render</div>
  <label class="tog"><input type="checkbox" id="shadows" checked> Cast shadows</label>
  <label class="tog"><input type="checkbox" id="terr" checked> Terrain surface</label>
  <label class="tog"><input type="checkbox" id="haze" checked> Atmospheric depth</label>
  <label class="tog"><input type="checkbox" id="edges"> Building outlines</label>

  <div class="lbl">Vertical exaggeration <span class="val" id="vv">1.0&times;</span></div>
  <input type="range" id="vex" min="0.5" max="2.5" step="0.1" value="1">
</div>

<div class="panel" id="info"></div>
<div id="tip">Drag to pan &middot; Scroll to zoom &middot; Click a building</div>

<script>
const BUILDINGS = __BUILDINGS__;
const TERRAIN = __TERRAIN__;

// --- lighting constants ----------------------------------------------------
const SUN_INTENSITY  = 0.95;
const AMBIENT_SKY    = 0.42;
const AMBIENT_GROUND = 0.17;
const SUN_TINT = { r: 26, g: 12, b: -12 };   // warm direct light
const SHADE_FLOOR = { r: 0.055, g: 0.062, b: 0.078 };
const HAZE     = { r: 74, g: 92, b: 116 };

__CORE__

// --- projection ------------------------------------------------------------
const c = document.getElementById('c'), ctx = c.getContext('2d');
let zoom = 0.42, panX = 0, panY = 0, vScale = 1.0;
const ANGLE = 30 * DEG, cosA = Math.cos(ANGLE), sinA = Math.sin(ANGLE), ySkew = 0.52;
let mode = 'real', selected = null;
let sun = { az: __AZ__, el: __EL__ }, L = sunVector(sun.az, sun.el);
let optShadow = true, optTerrain = true, optHaze = true, optEdges = false;

function project(x, z, y) {
  return [
    panX + zoom * (x * cosA - z * sinA),
    panY + zoom * ((x * cosA + z * sinA) * ySkew - y * vScale),
  ];
}
function depthOf(x, z) { return x * cosA + z * sinA; }

// Depth range drives atmospheric perspective.
let dMin = Infinity, dMax = -Infinity;
for (const b of BUILDINGS) {
  const d = depthOf(b.cx, b.cz);
  if (d < dMin) dMin = d; if (d > dMax) dMax = d;
}
function atmosOf(d) {
  if (!optHaze) return 0;
  return clamp(1 - (d - dMin) / (dMax - dMin), 0, 1) * 0.40;
}

// --- terrain ---------------------------------------------------------------
function terrainAt(ix, iz) { return TERRAIN.h[iz * TERRAIN.nx + ix]; }

// Hillshade the ground with the same sun that lights the buildings, so the two
// cannot disagree about where the light is coming from.
function terrainNormal(ix, iz) {
  const x0 = Math.max(0, ix - 1), x1 = Math.min(TERRAIN.nx - 1, ix + 1);
  const z0 = Math.max(0, iz - 1), z1 = Math.min(TERRAIN.nz - 1, iz + 1);
  const K = 2.2;   // shading-only relief exaggeration; geometry is unchanged
  const dzdx = K * (terrainAt(x1, iz) - terrainAt(x0, iz)) / ((x1 - x0) * TERRAIN.cell);
  const dzdn = K * (terrainAt(ix, z1) - terrainAt(ix, z0)) / ((z1 - z0) * TERRAIN.cell);
  const len = Math.hypot(dzdx, dzdn, 1);
  return { e: -dzdx / len, u: 1 / len, n: -dzdn / len };
}

const GROUND = { r: 132, g: 122, b: 101 };   // dry Mediterranean ground

function drawTerrain() {
  const cells = [];
  for (let iz = 0; iz < TERRAIN.nz - 1; iz++) {
    for (let ix = 0; ix < TERRAIN.nx - 1; ix++) {
      if (!TERRAIN.mask[iz * TERRAIN.nx + ix]) continue;
      const x = TERRAIN.x0 + ix * TERRAIN.cell, z = TERRAIN.z0 + iz * TERRAIN.cell;
      cells.push([depthOf(x, z), ix, iz, x, z]);
    }
  }
  cells.sort((a, b) => a[0] - b[0]);

  for (const [d, ix, iz, x, z] of cells) {
    const s = TERRAIN.cell;
    const p = [
      project(x, z, terrainAt(ix, iz)),
      project(x + s, z, terrainAt(ix + 1, iz)),
      project(x + s, z + s, terrainAt(ix + 1, iz + 1)),
      project(x, z + s, terrainAt(ix, iz + 1)),
    ];
    const n = terrainNormal(ix, iz);
    const ndotl = n.e * L.e + n.u * L.u + n.n * L.n;
    const cellIdx = iz * TERRAIN.nx + ix;
    const fade = TERRAIN.fade[cellIdx];
    const baseColor = (TERRAIN.rgb && TERRAIN.rgb[cellIdx]) ? {
      r: TERRAIN.rgb[cellIdx][0],
      g: TERRAIN.rgb[cellIdx][1],
      b: TERRAIN.rgb[cellIdx][2],
    } : GROUND;
    // Lower sky ambient on the ground than on roofs: it lets N.L carry the relief,
    // which is the only cue for a 150 m hillside at overview zoom.
    ctx.fillStyle = mixToBackground(light(baseColor, ndotl, 0.62, 1, atmosOf(d)), 1 - fade);
    ctx.beginPath();
    ctx.moveTo(p[0][0], p[0][1]);
    for (let i = 1; i < 4; i++) ctx.lineTo(p[i][0], p[i][1]);
    ctx.closePath();
    ctx.fill();
    // Hairline in the fill colour closes the seams between adjacent quads.
    ctx.strokeStyle = ctx.fillStyle; ctx.lineWidth = 1; ctx.stroke();
  }
}

// Background colour at the horizon, used to dissolve the terrain edge.
function backgroundRgb() {
  const warm = clamp((30 - sun.el) / 30, 0, 1);
  return { r: 40 + 60 * warm, g: 52 + 36 * warm, b: 70 + 12 * warm };
}
function mixToBackground(cssRgb, k) {
  if (k <= 0.001) return cssRgb;
  const m = cssRgb.match(/\d+/g);
  const bg = backgroundRgb();
  return `rgb(${(+m[0] + (bg.r - +m[0]) * k) | 0},${(+m[1] + (bg.g - +m[1]) * k) | 0},${(+m[2] + (bg.b - +m[2]) * k) | 0})`;
}

// --- cast shadows ----------------------------------------------------------
// Rendered into an offscreen buffer at full opacity, then composited once, so
// overlapping shadows in the dense fabric do not stack into black holes.
const shadowCanvas = document.createElement('canvas');
const sctx = shadowCanvas.getContext('2d');

function drawShadows() {
  if (L.u <= 0.06) return;                       // sun on the horizon: no usable shadow
  shadowCanvas.width = c.width; shadowCanvas.height = c.height;
  sctx.setTransform(1, 0, 0, 1, 0, 0);
  sctx.clearRect(0, 0, c.width, c.height);
  sctx.scale(DPR, DPR);
  sctx.fillStyle = '#000';

  for (const b of BUILDINGS) {
    const k = b.h / L.u;
    const ox = -L.e * k, oz = -L.n * k;          // roof point dropped onto the ground
    const pts = b.pts, n = pts.length;

    sctx.beginPath();
    let started = false;
    for (let i = 0; i < n; i++) {
      const [sx, sy] = project(pts[i][0] + ox, pts[i][1] + oz, b.y);
      if (!started) { sctx.moveTo(sx, sy); started = true; } else sctx.lineTo(sx, sy);
    }
    sctx.closePath();
    if (b.holes && b.holes.length > 0) {
      for (const hPts of b.holes) {
        if (hPts.length < 3) continue;
        const [hx0, hy0] = project(hPts[0][0] + ox, hPts[0][1] + oz, b.y);
        sctx.moveTo(hx0, hy0);
        for (let j = 1; j < hPts.length; j++) {
          const [hxj, hyj] = project(hPts[j][0] + ox, hPts[j][1] + oz, b.y);
          sctx.lineTo(hxj, hyj);
        }
        sctx.closePath();
      }
    }
    sctx.fill("evenodd");

    // Skirt joining the footprint to its displaced copy: the shadow of the walls.
    for (let i = 0; i < n - 1; i++) {
      const a0 = project(pts[i][0], pts[i][1], b.y);
      const a1 = project(pts[i + 1][0], pts[i + 1][1], b.y);
      const b1 = project(pts[i + 1][0] + ox, pts[i + 1][1] + oz, b.y);
      const b0 = project(pts[i][0] + ox, pts[i][1] + oz, b.y);
      sctx.beginPath();
      sctx.moveTo(a0[0], a0[1]); sctx.lineTo(a1[0], a1[1]);
      sctx.lineTo(b1[0], b1[1]); sctx.lineTo(b0[0], b0[1]);
      sctx.closePath(); sctx.fill();
    }
  }
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 0.30;
  ctx.drawImage(shadowCanvas, 0, 0);
  ctx.restore();
}

// --- colour ramps ----------------------------------------------------------
const VIRIDIS = [[68,1,84],[59,82,139],[33,145,140],[94,201,98],[253,231,37]];
function ramp(stops, t) {
  t = clamp(t, 0, 1) * (stops.length - 1);
  const i = Math.min(stops.length - 2, Math.floor(t)), f = t - i;
  return { r: stops[i][0] + (stops[i+1][0] - stops[i][0]) * f,
           g: stops[i][1] + (stops[i+1][1] - stops[i][1]) * f,
           b: stops[i][2] + (stops[i+1][2] - stops[i][2]) * f };
}
const HEAT = [[34,197,94],[250,204,21],[239,68,68]];

// Small deterministic per-building tone jitter. Real roofs of the same material
// are not the same pixel value; without this a Sentinel-2 tint reads as plastic.
function jitter(bid) {
  let h = 0;
  for (let i = 0; i < bid.length; i++) h = (h * 31 + bid.charCodeAt(i)) | 0;
  return ((h >>> 0) % 1000) / 1000 - 0.5;
}

function baseColour(b) {
  if (mode === 'real') {
    const c0 = hexToRgb(b.roof_hex);
    const j = jitter(b.bid) * 22;
    let r = c0.r + j, g = c0.g + j, bl = c0.b + j;
    // Sentinel-2 saturates on bright roofs; pull the top end back towards a
    // plausible render value so those buildings keep their form in sunlight.
    const lum = 0.2126 * r + 0.7152 * g + 0.0722 * bl;
    if (lum > 195) {
      const k = Math.min(1, (lum - 195) / 60) * 0.45;
      r += (198 - r) * k; g += (190 - g) * k; bl += (176 - bl) * k;
    }
    return { r, g, b: bl };
  }
  if (mode === 'height') return ramp(VIRIDIS, (b.h_ens - 3) / 33);
  if (mode === 'morpho') return ramp(HEAT, b.shared / 0.8);
  return ramp(HEAT, b.slope / 22);
}

// --- buildings -------------------------------------------------------------
function drawBuildings() {
  for (const b of BUILDINGS) {
    const sel = b.bid === selected;
    const rgb = sel ? { r: 56, g: 189, b: 248 } : baseColour(b);
    const atmos = atmosOf(depthOf(b.cx, b.cz));
    const pts = b.pts, n = pts.length;
    const yBase = b.y, yRoof = b.y + b.h;

    const baseP = [], roofP = [];
    for (let i = 0; i < n; i++) {
      baseP.push(project(pts[i][0], pts[i][1], yBase));
      roofP.push(project(pts[i][0], pts[i][1], yRoof));
    }

    for (let i = 0; i < n - 1; i++) {
      const dx = pts[i+1][0] - pts[i][0], dz = pts[i+1][1] - pts[i][1];
      const nx = dz, nz = -dx;
      if (nx * cosA + nz * sinA < 0) continue;            // back face

      const len = Math.hypot(nx, nz) || 1;
      const ndotl = (nx / len) * L.e + (nz / len) * L.n;  // wall normal is horizontal

      // A wall that is part of a party wall never sees direct sun at its base.
      const occl = 1 - 0.55 * clamp(b.shared, 0, 1);
      const svfBase = skyViewFactor(b.h, b.w_gap, 0) * occl;
      const svfTop  = skyViewFactor(b.h, b.w_gap, 1);

      const g = ctx.createLinearGradient(baseP[i][0], baseP[i][1], roofP[i][0], roofP[i][1]);
      g.addColorStop(0, light(rgb, ndotl, svfBase, 1, atmos));
      g.addColorStop(1, light(rgb, ndotl, svfTop, 1, atmos));
      ctx.fillStyle = g;

      ctx.beginPath();
      ctx.moveTo(baseP[i][0], baseP[i][1]);
      ctx.lineTo(baseP[i+1][0], baseP[i+1][1]);
      ctx.lineTo(roofP[i+1][0], roofP[i+1][1]);
      ctx.lineTo(roofP[i][0], roofP[i][1]);
      ctx.closePath();
      ctx.fill();
      if (optEdges) { ctx.strokeStyle = 'rgba(0,0,0,.22)'; ctx.lineWidth = .5; ctx.stroke(); }
      else { ctx.strokeStyle = ctx.fillStyle; ctx.lineWidth = .6; ctx.stroke(); }
    }

    if (b.holes && b.holes.length > 0) {
      for (const hPts of b.holes) {
        const m = hPts.length;
        if (m < 3) continue;
        const hBaseP = [], hRoofP = [];
        for (let i = 0; i < m; i++) {
          hBaseP.push(project(hPts[i][0], hPts[i][1], yBase));
          hRoofP.push(project(hPts[i][0], hPts[i][1], yRoof));
        }
        for (let i = 0; i < m - 1; i++) {
          const dx = hPts[i+1][0] - hPts[i][0], dz = hPts[i+1][1] - hPts[i][1];
          const nx = -dz, nz = dx;
          if (nx * cosA + nz * sinA < 0) continue; // back face

          const len = Math.hypot(nx, nz) || 1;
          const ndotl = (nx / len) * L.e + (nz / len) * L.n;
          const svfBase = skyViewFactor(b.h, Math.max(2, b.w_gap), 0) * 0.45;
          const svfTop  = skyViewFactor(b.h, Math.max(2, b.w_gap), 1) * 0.90;

          const g = ctx.createLinearGradient(hBaseP[i][0], hBaseP[i][1], hRoofP[i][0], hRoofP[i][1]);
          g.addColorStop(0, light(rgb, ndotl, svfBase, 1, atmos));
          g.addColorStop(1, light(rgb, ndotl, svfTop, 1, atmos));
          ctx.fillStyle = g;

          ctx.beginPath();
          ctx.moveTo(hBaseP[i][0], hBaseP[i][1]);
          ctx.lineTo(hBaseP[i+1][0], hBaseP[i+1][1]);
          ctx.lineTo(hRoofP[i+1][0], hRoofP[i+1][1]);
          ctx.lineTo(hRoofP[i][0], hRoofP[i][1]);
          ctx.closePath();
          ctx.fill();
          if (optEdges) { ctx.strokeStyle = 'rgba(0,0,0,.22)'; ctx.lineWidth = .5; ctx.stroke(); }
          else { ctx.strokeStyle = ctx.fillStyle; ctx.lineWidth = .6; ctx.stroke(); }
        }
      }
    }

    ctx.fillStyle = light(rgb, L.u, 0.97, 1, atmos);     // roof normal is straight up
    ctx.beginPath();
    ctx.moveTo(roofP[0][0], roofP[0][1]);
    for (let i = 1; i < n; i++) ctx.lineTo(roofP[i][0], roofP[i][1]);
    ctx.closePath();
    if (b.holes && b.holes.length > 0) {
      for (const hPts of b.holes) {
        if (hPts.length < 3) continue;
        const h0 = project(hPts[0][0], hPts[0][1], yRoof);
        ctx.moveTo(h0[0], h0[1]);
        for (let j = 1; j < hPts.length; j++) {
          const hj = project(hPts[j][0], hPts[j][1], yRoof);
          ctx.lineTo(hj[0], hj[1]);
        }
        ctx.closePath();
      }
    }
    ctx.fill('evenodd');
    if (sel) { ctx.strokeStyle = '#fff'; ctx.lineWidth = 1.6; ctx.stroke(); }
    else if (optEdges) { ctx.strokeStyle = 'rgba(0,0,0,.25)'; ctx.lineWidth = .5; ctx.stroke(); }
    else { ctx.strokeStyle = ctx.fillStyle; ctx.lineWidth = .6; ctx.stroke(); }
  }
}

// --- frame -----------------------------------------------------------------
let DPR = Math.min(window.devicePixelRatio || 1, 2);

function drawSky() {
  const g = ctx.createLinearGradient(0, 0, 0, window.innerHeight);
  const warm = clamp((30 - sun.el) / 30, 0, 1);          // low sun warms the horizon
  g.addColorStop(0, '#0b1120');
  g.addColorStop(0.62, `rgb(${28 + 40 * warm | 0},${38 + 26 * warm | 0},${56 + 8 * warm | 0})`);
  g.addColorStop(1, `rgb(${58 + 90 * warm | 0},${70 + 52 * warm | 0},${88 + 14 * warm | 0})`);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, window.innerWidth, window.innerHeight);
}

let pending = false;
function requestDraw() {
  if (pending) return;
  pending = true;
  requestAnimationFrame(draw);
}

function draw() {
  pending = false;
  drawSky();
  if (optTerrain) drawTerrain();
  if (optShadow) drawShadows();
  drawBuildings();
}

// --- interaction -----------------------------------------------------------
BUILDINGS.sort((a, b) => depthOf(a.cx, a.cz) - depthOf(b.cx, b.cz));

function resize() {
  DPR = Math.min(window.devicePixelRatio || 1, 2);
  c.width = window.innerWidth * DPR;
  c.height = window.innerHeight * DPR;
  c.style.width = window.innerWidth + 'px';
  c.style.height = window.innerHeight + 'px';
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  requestDraw();
}
window.addEventListener('resize', () => { resize(); fitView(); requestDraw(); });

let drag = false, lx = 0, ly = 0;
c.addEventListener('mousedown', e => { drag = true; lx = e.clientX; ly = e.clientY; });
window.addEventListener('mouseup', () => { drag = false; });
window.addEventListener('mousemove', e => {
  if (!drag) return;
  panX += e.clientX - lx; panY += e.clientY - ly;
  lx = e.clientX; ly = e.clientY;
  requestDraw();
});
c.addEventListener('wheel', e => {
  e.preventDefault();
  const f = e.deltaY < 0 ? 1.1 : 1 / 1.1;
  zoom = clamp(zoom * f, 0.08, 6);
  requestDraw();
}, { passive: false });

function updateSun() {
  const day = +document.getElementById('day').value;
  const hour = +document.getElementById('hour').value;
  const g = 2 * Math.PI / 365 * (day - 1 + (hour - 12) / 24);
  const eq = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g)
           - 0.014615 * Math.cos(2*g) - 0.040849 * Math.sin(2*g));
  const dec = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g)
            - 0.006758 * Math.cos(2*g) + 0.000907 * Math.sin(2*g)
            - 0.002697 * Math.cos(3*g) + 0.00148 * Math.sin(3*g);
  const tst = hour * 60 + eq + 4 * __LON__ - 60;
  const ha = (tst / 4 - 180) * DEG;
  const lat = __LAT__ * DEG;
  let cz = Math.sin(lat) * Math.sin(dec) + Math.cos(lat) * Math.cos(dec) * Math.cos(ha);
  cz = clamp(cz, -1, 1);
  const zen = Math.acos(cz);
  sun.el = 90 - zen / DEG;
  const sz = Math.sin(zen);
  if (Math.abs(sz) < 1e-6) sun.az = 180;
  else {
    let ca = clamp((Math.sin(dec) - Math.sin(lat) * cz) / (Math.cos(lat) * sz), -1, 1);
    sun.az = Math.acos(ca) / DEG;
    if (ha > 0) sun.az = 360 - sun.az;
  }
  L = sunVector(sun.az, sun.el);

  const hh = Math.floor(hour), mm = Math.round((hour - hh) * 60);
  document.getElementById('hv').textContent = `${String(hh).padStart(2,'0')}:${String(mm).padStart(2,'0')}`;
  const d = new Date(2025, 0, day);
  document.getElementById('dv').textContent =
    d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
  document.getElementById('sun').textContent =
    sun.el > 0 ? `azimuth ${sun.az.toFixed(0)}° · elevation ${sun.el.toFixed(0)}°`
               : 'sun below the horizon';
  requestDraw();
}

document.querySelectorAll('[data-mode]').forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll('[data-mode]').forEach(x => x.classList.remove('on'));
    btn.classList.add('on');
    mode = btn.dataset.mode;
    requestDraw();
  };
});
document.getElementById('hour').oninput = updateSun;
document.getElementById('day').oninput = updateSun;
document.getElementById('shadows').onchange = e => { optShadow = e.target.checked; requestDraw(); };
document.getElementById('terr').onchange = e => { optTerrain = e.target.checked; requestDraw(); };
document.getElementById('haze').onchange = e => { optHaze = e.target.checked; requestDraw(); };
document.getElementById('edges').onchange = e => { optEdges = e.target.checked; requestDraw(); };
document.getElementById('vex').oninput = e => {
  vScale = +e.target.value;
  document.getElementById('vv').textContent = vScale.toFixed(1) + '×';
  requestDraw();
};

// Frame the model: project its corners at unit zoom, then solve for the zoom and
// pan that fit it. Hard-coding a zoom only ever suits one area of interest.
function fitView(margin = 0.86) {
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  const z0 = zoom, px = panX, py = panY;
  zoom = 1; panX = 0; panY = 0;
  const sample = (x, z, y) => {
    const [sx, sy] = project(x, z, y);
    if (sx < minX) minX = sx; if (sx > maxX) maxX = sx;
    if (sy < minY) minY = sy; if (sy > maxY) maxY = sy;
  };
  for (const b of BUILDINGS) { sample(b.cx, b.cz, b.y); sample(b.cx, b.cz, b.y + b.h); }
  const tx1 = TERRAIN.x0 + (TERRAIN.nx - 1) * TERRAIN.cell;
  const tz1 = TERRAIN.z0 + (TERRAIN.nz - 1) * TERRAIN.cell;
  for (const [x, z] of [[TERRAIN.x0, TERRAIN.z0], [tx1, TERRAIN.z0],
                        [tx1, tz1], [TERRAIN.x0, tz1]]) sample(x, z, 0);
  zoom = z0; panX = px; panY = py;

  const w = maxX - minX, h = maxY - minY;
  if (!(w > 0 && h > 0)) return;
  zoom = Math.min(window.innerWidth / w, window.innerHeight / h) * margin;
  panX = window.innerWidth / 2 - zoom * (minX + maxX) / 2;
  panY = window.innerHeight / 2 - zoom * (minY + maxY) / 2;
}

document.getElementById('nb').textContent = BUILDINGS.length.toLocaleString();
{
  let lo = Infinity, hi = -Infinity;
  for (const b of BUILDINGS) { if (b.y < lo) lo = b.y; if (b.y > hi) hi = b.y; }
  document.getElementById('relief').textContent = `${Math.round(hi - lo)} m`;
}
resize();
fitView();
updateSun();
</script></body></html>
"""


def render_html(
    buildings, terrain, day_of_year=166, hour_local=16.0, title="ALGER-3D", subtitle=""
):
    """Return the complete single-file viewer as an HTML string."""
    az, el = solar_position(day_of_year, hour_local)
    core = _RENDER_CORE
    return (
        _HTML.replace("__BUILDINGS__", json.dumps(buildings, separators=(",", ":")))
        .replace("__TERRAIN__", json.dumps(terrain, separators=(",", ":")))
        .replace("__CORE__", core)
        .replace("__AZ__", f"{az:.2f}")
        .replace("__EL__", f"{el:.2f}")
        .replace("__DAY__", str(day_of_year))
        .replace("__HOUR__", str(hour_local))
        .replace("__LAT__", str(ALGIERS_LAT))
        .replace("__LON__", str(ALGIERS_LON))
        .replace("__TITLE__", title)
        .replace("__SUBTITLE__", subtitle)
        .replace("__TERRAIN_SOURCE__", terrain.get("source", TERRAIN_FALLBACK_LABEL))
    )
