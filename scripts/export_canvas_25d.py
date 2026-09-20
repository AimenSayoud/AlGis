"""Generate a 100% WebGL-independent 2.5D Canvas Architectural Viewer for ALGER-3D.

Uses pure HTML5 2D Canvas (CanvasRenderingContext2D).
Requires ZERO WebGL, ZERO hardware acceleration, and ZERO Web Workers.
Runs on ANY browser, even when WebGL is completely disabled in Chrome.
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path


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
    with open(geojson_path, "r", encoding="utf-8") as f:
        gj = json.load(f)

    c_lng = 3.055666
    c_lat = 36.783172
    m_per_deg_lat = 110980.0
    m_per_deg_lng = 111320.0 * math.cos(math.radians(c_lat))

    all_z_base = [attr_map[feat["properties"]["bid"]]["z_base"] for feat in gj["features"] if feat["properties"].get("bid") in attr_map and attr_map[feat["properties"]["bid"]].get("z_base") is not None]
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
        elif geom["type"] == "MultiPolygon":
            exterior = coords[0][0]
        else:
            continue

        pts = []
        for lon, lat in exterior:
            x = (lon - c_lng) * m_per_deg_lng
            z = -(lat - c_lat) * m_per_deg_lat  # North is -Z
            pts.append([round(x, 1), round(z, 1)])

        # Centroid for depth sorting
        cx = sum(p[0] for p in pts) / len(pts)
        cz = sum(p[1] for p in pts) / len(pts)

        h = float(attrs.get("render_h") or attrs.get("h_ens") or 10.0)
        z_base = float(attrs.get("z_base") or 0.0)
        y_ground = z_base - z_min_base

        buildings.append({
            "bid": bid,
            "district": attrs.get("district") or "algiers",
            "pts": pts,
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
            "dh": round(float(attrs["dh_2016_2023"]), 1) if attrs.get("dh_2016_2023") is not None else None,
            "growth": int(attrs.get("flag_growth") or 0)
        })

    payload_json = json.dumps(buildings, separators=(",", ":"))

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ALGER-3D — 2.5D Canvas Axonometric Explorer (Zero-WebGL)</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: #090d16; color: #e2e8f0; overflow: hidden; height: 100vh;
    }}
    #renderCanvas {{ position: absolute; top: 0; left: 0; width: 100vw; height: 100vh; display: block; }}

    /* Glassmorphism Header */
    .header-bar {{
      position: absolute; top: 16px; left: 16px; z-index: 10;
      background: rgba(15, 23, 42, 0.94); backdrop-filter: blur(14px);
      border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 12px;
      padding: 14px 20px; box-shadow: 0 8px 32px rgba(0, 0, 0, 0.6);
      max-width: 440px; pointer-events: auto;
    }}
    .header-bar h1 {{ font-size: 18px; font-weight: 700; color: #38bdf8; display: flex; align-items: center; gap: 8px; }}
    .header-bar p {{ font-size: 12px; color: #94a3b8; margin-top: 4px; line-height: 1.4; }}
    .kpi-row {{ display: flex; gap: 8px; margin-top: 10px; }}
    .kpi-pill {{
      background: rgba(30, 41, 59, 0.85); border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: 6px; padding: 4px 8px; font-size: 11px; color: #cbd5e1;
    }}
    .kpi-pill b {{ color: #4ade80; }}

    /* Control Panel */
    .control-panel {{
      position: absolute; top: 16px; right: 16px; z-index: 10;
      background: rgba(15, 23, 42, 0.94); backdrop-filter: blur(14px);
      border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 12px;
      padding: 16px; width: 295px; box-shadow: 0 8px 32px rgba(0, 0, 0, 0.6);
      pointer-events: auto;
    }}
    .panel-section {{ margin-bottom: 14px; }}
    .panel-title {{ font-size: 11px; text-transform: uppercase; font-weight: 700; color: #94a3b8; letter-spacing: 0.8px; margin-bottom: 8px; }}

    .btn-group {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
    .btn {{
      background: rgba(30, 41, 59, 0.8); border: 1px solid rgba(255, 255, 255, 0.12);
      color: #cbd5e1; padding: 7px 10px; border-radius: 6px; font-size: 12px;
      font-weight: 500; cursor: pointer; transition: all 0.2s; text-align: left;
    }}
    .btn:hover {{ background: rgba(51, 65, 85, 0.95); color: #fff; }}
    .btn.active {{ background: #0284c7; border-color: #38bdf8; color: #fff; font-weight: 600; box-shadow: 0 0 12px rgba(2, 132, 199, 0.5); }}

    .bookmark-list {{ display: flex; flex-direction: column; gap: 5px; }}
    .btn-fly {{
      background: rgba(30, 41, 59, 0.6); border: 1px solid rgba(255, 255, 255, 0.08);
      color: #94a3b8; padding: 6px 10px; border-radius: 6px; font-size: 11.5px;
      cursor: pointer; transition: all 0.15s; text-align: left;
    }}
    .btn-fly:hover {{ background: rgba(56, 189, 248, 0.2); border-color: #38bdf8; color: #e2e8f0; }}

    .legend-box {{
      margin-top: 10px; padding: 8px 10px; background: rgba(15, 23, 42, 0.7);
      border-radius: 6px; border: 1px solid rgba(255, 255, 255, 0.08); font-size: 11px;
    }}
    .legend-gradient {{
      height: 8px; border-radius: 4px; margin: 6px 0;
      background: linear-gradient(to right, #fde725, #5ec962, #21918c, #3b528b, #440154);
    }}
    .legend-labels {{ display: flex; justify-content: space-between; color: #94a3b8; font-size: 10px; }}

    /* Building Inspector Card */
    .inspector-card {{
      position: absolute; bottom: 24px; left: 16px; z-index: 10;
      background: rgba(15, 23, 42, 0.94); backdrop-filter: blur(14px);
      border: 1px solid rgba(56, 189, 248, 0.4); border-radius: 12px;
      padding: 14px 18px; width: 340px; box-shadow: 0 12px 36px rgba(0,0,0,0.6);
      display: none; pointer-events: auto;
    }}
    .inspector-card h3 {{ font-size: 14px; color: #38bdf8; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; }}
    .inspector-card .close-btn {{ cursor: pointer; color: #94a3b8; font-size: 16px; }}
    .prop-table {{ width: 100%; font-size: 11.5px; border-collapse: collapse; }}
    .prop-table td {{ padding: 3px 0; }}
    .prop-table td:first-child {{ color: #94a3b8; }}
    .prop-table td:last-child {{ text-align: right; font-weight: 600; color: #f1f5f9; }}

    /* Instructions Hint */
    .instructions-hint {{
      position: absolute; bottom: 16px; left: 50%; transform: translateX(-50%);
      background: rgba(15, 23, 42, 0.85); backdrop-filter: blur(8px);
      border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 20px;
      padding: 6px 18px; font-size: 11.5px; color: #cbd5e1; pointer-events: none; z-index: 5;
    }}
  </style>
</head>
<body>

  <canvas id="renderCanvas"></canvas>

  <div class="header-bar">
    <h1>🏛️ ALGER-3D Axonometric Model</h1>
    <p>Pure HTML5 2D Canvas extrusion. Runs with 100% reliability on any machine with <b>ZERO WebGL</b> requirement.</p>
    <div class="kpi-row">
      <div class="kpi-pill">Mode: <b>Pure 2D Canvas (No WebGL)</b></div>
      <div class="kpi-pill">Buildings: <b>2,544</b></div>
    </div>
  </div>

  <div class="control-panel">
    <div class="panel-section">
      <div class="panel-title">3D Symbology Mode</div>
      <div class="btn-group">
        <button class="btn active" id="mode-height" onclick="setMode('height')">🌈 Height Ramp</button>
        <button class="btn" id="mode-roof" onclick="setMode('roof')">🛰️ Sentinel-2 Roof</button>
        <button class="btn" id="mode-morpho" onclick="setMode('morpho')">🏘️ Shared Walls</button>
        <button class="btn" id="mode-slope" onclick="setMode('slope')">⛰️ Hillside Slope</button>
      </div>
      <div class="legend-box" id="legend-box">
        <div id="legend-title" style="font-weight: 600; color: #e2e8f0;">Building Height (m)</div>
        <div class="legend-gradient" id="legend-gradient"></div>
        <div class="legend-labels" id="legend-labels">
          <span>3 m</span><span>12 m</span><span>22 m</span><span>35+ m</span>
        </div>
      </div>
    </div>

    <div class="panel-section">
      <div class="panel-title">3D Viewpoints</div>
      <div class="bookmark-list">
        <button class="btn-fly" onclick="setViewpoint(250, -350, 1.35)">🕌 Casbah Citadel & Medina</button>
        <button class="btn-fly" onclick="setViewpoint(-280, 750, 1.25)">🌊 Bab El Oued Waterfront</button>
        <button class="btn-fly" onclick="setViewpoint(-120, -900, 1.25)">🏔️ Telemly Steep Slopes</button>
        <button class="btn-fly" onclick="setViewpoint(0, 0, 0.75)">🌅 Whole Study Area</button>
      </div>
    </div>

    <div class="panel-section" style="margin-bottom: 0;">
      <div class="panel-title">Vertical Scale Exaggeration</div>
      <input type="range" id="vscale-slider" min="0.5" max="2.5" step="0.1" value="1.0" style="width: 100%; cursor: pointer;" oninput="vScale = parseFloat(this.value); requestRedraw();">
      <div style="display: flex; justify-content: space-between; font-size: 10px; color: #64748b; margin-top: 2px;">
        <span>0.5x</span><span>1.0x (Real)</span><span>2.5x</span>
      </div>
    </div>
  </div>

  <div class="inspector-card" id="inspector">
    <h3>
      <span id="insp-title">🏛️ Building Telemetry</span>
      <span class="close-btn" onclick="closeInspector()">×</span>
    </h3>
    <table class="prop-table">
      <tr><td>Building ID</td><td id="insp-bid" style="font-family: monospace; font-size: 10px;">-</td></tr>
      <tr><td>District</td><td id="insp-district">-</td></tr>
      <tr><td>Ensemble Height (h_ens)</td><td id="insp-h" style="color: #38bdf8;">-</td></tr>
      <tr><td>Render Height (render_h)</td><td id="insp-render-h">-</td></tr>
      <tr><td>Roof Elevation (z_roof)</td><td id="insp-zroof">-</td></tr>
      <tr><td>Ground Elevation (z_base)</td><td id="insp-zbase">-</td></tr>
      <tr><td>Terrain Slope</td><td id="insp-slope">-</td></tr>
      <tr><td>Footprint Area</td><td id="insp-area">-</td></tr>
      <tr><td>Party Wall (Shared Ratio)</td><td id="insp-walls">-</td></tr>
      <tr><td>Street Canyon Width</td><td id="insp-wgap">-</td></tr>
      <tr><td>2016-2023 Height Change</td><td id="insp-dh">-</td></tr>
    </table>
  </div>

  <div class="instructions-hint">
    Drag to Pan • Scroll to Zoom • Click any building for full telemetry
  </div>

  <script>
    const BUILDINGS = {payload_json};

    const canvas = document.getElementById('renderCanvas');
    const ctx = canvas.getContext('2d');

    // Camera & Transform
    let zoom = 0.85;
    let panX = window.innerWidth / 2;
    let panY = window.innerHeight / 2 + 100;
    let vScale = 1.0;
    let currentMode = 'height';
    let selectedBid = null;

    // Projection Angles (Cavalier / Oblique Axonometric: 45° angle, foreshortened Y)
    const cosA = Math.cos(Math.PI / 4);
    const sinA = Math.sin(Math.PI / 4);
    const ySkew = 0.58; // projection foreshortening

    function resize() {{
      canvas.width = window.innerWidth * window.devicePixelRatio;
      canvas.height = window.innerHeight * window.devicePixelRatio;
      ctx.scale(window.devicePixelRatio, window.devicePixelRatio);
      requestRedraw();
    }}
    window.addEventListener('resize', resize);

    // Color helpers
    function getViridis(t) {{
      t = Math.max(0, Math.min(1, t));
      const c = [
        [0.99, 0.90, 0.14],
        [0.37, 0.79, 0.38],
        [0.13, 0.57, 0.55],
        [0.23, 0.32, 0.54],
        [0.27, 0.00, 0.33]
      ];
      const idx = Math.min(3, Math.floor(t * 4));
      const lt = (t * 4) - idx;
      const r = Math.round((c[idx][0] + (c[idx+1][0] - c[idx][0]) * lt) * 255);
      const g = Math.round((c[idx][1] + (c[idx+1][1] - c[idx][1]) * lt) * 255);
      const b = Math.round((c[idx][2] + (c[idx+1][2] - c[idx][2]) * lt) * 255);
      return `rgb(${{r}},${{g}},${{b}})`;
    }}

    function shadeColor(colorHex, factor) {{
      let r = 180, g = 180, b = 180;
      if (colorHex.startsWith('#')) {{
        r = parseInt(colorHex.slice(1, 3), 16) || 180;
        g = parseInt(colorHex.slice(3, 5), 16) || 180;
        b = parseInt(colorHex.slice(5, 7), 16) || 180;
      }} else if (colorHex.startsWith('rgb')) {{
        const m = colorHex.match(/\d+/g);
        if (m) {{ r = +m[0]; g = +m[1]; b = +m[2]; }}
      }}
      r = Math.min(255, Math.max(0, Math.round(r * factor)));
      g = Math.min(255, Math.max(0, Math.round(g * factor)));
      b = Math.min(255, Math.max(0, Math.round(b * factor)));
      return `rgb(${{r}},${{g}},${{b}})`;
    }}

    // Sort buildings from back to front (Painter's Algorithm)
    // In our projection, depth increases as Z increases and X increases
    BUILDINGS.sort((a, b) => {{
      const depthA = a.cx * cosA + a.cz * sinA + a.y * 0.4;
      const depthB = b.cx * cosA + b.cz * sinA + b.y * 0.4;
      return depthA - depthB;
    }});

    function project(x, z, yElev) {{
      const sx = panX + zoom * (x * cosA - z * sinA);
      const sy = panY + zoom * (x * cosA * ySkew + z * sinA * ySkew - yElev * vScale);
      return [sx, sy];
    }}

    let redrawPending = false;
    function requestRedraw() {{
      if (!redrawPending) {{
        redrawPending = true;
        requestAnimationFrame(draw);
      }}
    }}

    function draw() {{
      redrawPending = false;
      ctx.fillStyle = '#090d16';
      ctx.fillRect(0, 0, window.innerWidth, window.innerHeight);

      // Draw faint metric coordinate grid
      ctx.strokeStyle = '#1e293b';
      ctx.lineWidth = 0.5;
      for (let g = -1500; g <= 1500; g += 300) {{
        const [x1, y1] = project(g, -1500, 0);
        const [x2, y2] = project(g, 1500, 0);
        ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
        const [x3, y3] = project(-1500, g, 0);
        const [x4, y4] = project(1500, g, 0);
        ctx.beginPath(); ctx.moveTo(x3, y3); ctx.lineTo(x4, y4); ctx.stroke();
      }}

      // Draw each 3D extruded building
      BUILDINGS.forEach(b => {{
        const isSelected = (b.bid === selectedBid);
        let baseColor = '#b79170';
        if (currentMode === 'height') {{
          baseColor = getViridis((b.h_ens - 3) / 35);
        }} else if (currentMode === 'roof') {{
          baseColor = b.roof_hex;
        }} else if (currentMode === 'morpho') {{
          const t = Math.min(1, b.shared / 0.8);
          baseColor = `hsl(${{Math.round(180 - 180 * t)}}, 85%, 50%)`;
        }} else if (currentMode === 'slope') {{
          const t = Math.min(1, b.slope / 25);
          baseColor = `hsl(${{Math.round(120 - 120 * t)}}, 85%, 50%)`;
        }}

        if (isSelected) baseColor = '#38bdf8';

        const wallColorWest = shadeColor(baseColor, 0.65);
        const wallColorSouth = shadeColor(baseColor, 0.80);
        const roofColor = isSelected ? '#38bdf8' : baseColor;

        const pts = b.pts;
        const n = pts.length;
        const yBase = b.y;
        const yRoof = b.y + b.h;

        // Project base & roof
        const baseProj = [];
        const roofProj = [];
        for (let i = 0; i < n; i++) {{
          baseProj.push(project(pts[i][0], pts[i][1], yBase));
          roofProj.push(project(pts[i][0], pts[i][1], yRoof));
        }}

        // Draw vertical walls
        for (let i = 0; i < n - 1; i++) {{
          const dx = pts[i+1][0] - pts[i][0];
          const dz = pts[i+1][1] - pts[i][1];

          // Face normal dot product with view direction for culling backfaces
          const nx = dz;
          const nz = -dx;
          if (nx * cosA + nz * sinA < 0) continue; // backface culling

          const isEastWest = Math.abs(dx) > Math.abs(dz);
          ctx.fillStyle = isEastWest ? wallColorWest : wallColorSouth;
          ctx.strokeStyle = 'rgba(0,0,0,0.3)';
          ctx.lineWidth = 0.5;

          ctx.beginPath();
          ctx.moveTo(baseProj[i][0], baseProj[i][1]);
          ctx.lineTo(baseProj[i+1][0], baseProj[i+1][1]);
          ctx.lineTo(roofProj[i+1][0], roofProj[i+1][1]);
          ctx.lineTo(roofProj[i][0], roofProj[i][1]);
          ctx.closePath();
          ctx.fill();
          ctx.stroke();
        }}

        // Draw horizontal roof
        ctx.fillStyle = roofColor;
        ctx.strokeStyle = isSelected ? '#ffffff' : 'rgba(255,255,255,0.2)';
        ctx.lineWidth = isSelected ? 1.5 : 0.6;

        ctx.beginPath();
        ctx.moveTo(roofProj[0][0], roofProj[0][1]);
        for (let i = 1; i < n; i++) {{
          ctx.lineTo(roofProj[i][0], roofProj[i][1]);
        }}
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }});
    }}

    // Interaction: Pan & Zoom
    let isDragging = false;
    let lastX = 0, lastY = 0;

    canvas.addEventListener('mousedown', e => {{
      isDragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
    }});

    window.addEventListener('mouseup', () => {{ isDragging = false; }});

    window.addEventListener('mousemove', e => {{
      if (isDragging) {{
        panX += (e.clientX - lastX);
        panY += (e.clientY - lastY);
        lastX = e.clientX;
        lastY = e.clientY;
        requestRedraw();
      }}
    }});

    canvas.addEventListener('wheel', e => {{
      e.preventDefault();
      const zoomFactor = e.deltaY < 0 ? 1.12 : 0.89;
      zoom = Math.max(0.2, Math.min(5.0, zoom * zoomFactor));
      requestRedraw();
    }}, {{ passive: false }});

    // Click Selection (Raycast via point in polygon on roof)
    canvas.addEventListener('click', e => {{
      const mx = e.clientX;
      const my = e.clientY;

      let hit = null;
      // Search front-to-back
      for (let i = BUILDINGS.length - 1; i >= 0; i--) {{
        const b = BUILDINGS[i];
        const roofProj = b.pts.map(p => project(p[0], p[1], b.y + b.h));
        if (pointInPoly([mx, my], roofProj)) {{
          hit = b;
          break;
        }}
      }}

      if (hit) {{
        selectedBid = hit.bid;
        showInspector(hit);
        requestRedraw();
      }} else {{
        closeInspector();
      }}
    }});

    function pointInPoly(pt, poly) {{
      let inside = false;
      for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {{
        const xi = poly[i][0], yi = poly[i][1];
        const xj = poly[j][0], yj = poly[j][1];
        const intersect = ((yi > pt[1]) !== (yj > pt[1])) &&
          (pt[0] < (xj - xi) * (pt[1] - yi) / (yj - yi) + xi);
        if (intersect) inside = !inside;
      }}
      return inside;
    }}

    function showInspector(p) {{
      const card = document.getElementById('inspector');
      card.style.display = 'block';

      document.getElementById('insp-title').textContent = '🏛️ ' + (p.district ? p.district.toUpperCase() : 'BUILDING');
      document.getElementById('insp-bid').textContent = p.bid ? p.bid.substring(0, 18) + '...' : '-';
      document.getElementById('insp-district').textContent = p.district ? p.district.charAt(0).toUpperCase() + p.district.slice(1) : '-';
      document.getElementById('insp-h').textContent = (p.h_ens != null ? p.h_ens + ' m' : 'N/A') + (p.h_sd != null ? ' (±' + p.h_sd + ' m)' : '');
      document.getElementById('insp-render-h').textContent = p.h != null ? p.h + ' m' : '-';
      document.getElementById('insp-zroof').textContent = p.z_roof != null ? p.z_roof + ' m' : '-';
      document.getElementById('insp-zbase').textContent = p.z_base != null ? p.z_base + ' m' : '-';
      document.getElementById('insp-slope').textContent = (p.slope != null ? p.slope + '°' : '-');
      document.getElementById('insp-area').textContent = p.area != null ? p.area + ' m²' : '-';
      document.getElementById('insp-walls').textContent = p.shared != null ? Math.round(p.shared * 100) + '%' : '-';
      document.getElementById('insp-wgap').textContent = p.w_gap != null ? p.w_gap + ' m' : '-';
      
      const dh = p.dh;
      const dhEl = document.getElementById('insp-dh');
      if (dh != null) {{
        dhEl.textContent = (dh > 0 ? '+' : '') + dh + ' m' + (p.growth ? ' [Growth]' : '');
        dhEl.style.color = dh > 2 ? '#4ade80' : (dh < -2 ? '#f87171' : '#cbd5e1');
      }} else {{
        dhEl.textContent = 'None';
        dhEl.style.color = '#cbd5e1';
      }}
    }}

    function closeInspector() {{
      selectedBid = null;
      document.getElementById('inspector').style.display = 'none';
      requestRedraw();
    }}

    function setMode(mode) {{
      currentMode = mode;
      document.querySelectorAll('.btn-group .btn').forEach(b => b.classList.remove('active'));
      const activeBtn = document.getElementById('mode-' + mode);
      if (activeBtn) activeBtn.classList.add('active');

      const legendTitle = document.getElementById('legend-title');
      const legendGrad = document.getElementById('legend-gradient');
      const legendLabels = document.getElementById('legend-labels');

      if (mode === 'height') {{
        legendTitle.textContent = 'Building Height (h_ens)';
        legendGrad.style.background = 'linear-gradient(to right, #fde725, #5ec962, #21918c, #3b528b, #440154)';
        legendLabels.innerHTML = '<span>3 m</span><span>12 m</span><span>22 m</span><span>35+ m</span>';
      }} else if (mode === 'roof') {{
        legendTitle.textContent = 'Sentinel-2 Roof Colors';
        legendGrad.style.background = 'linear-gradient(to right, #e2dcd5, #b79170, #8c6239, #4a3828)';
        legendLabels.innerHTML = '<span>Terrace White</span><span>Clay Tile</span><span>Dark Roof</span>';
      }} else if (mode === 'morpho') {{
        legendTitle.textContent = 'Shared Walls (Medina Density)';
        legendGrad.style.background = 'linear-gradient(to right, #06b6d4, #eab308, #ef4444)';
        legendLabels.innerHTML = '<span>0% (Detached)</span><span>35% (Dense)</span><span>>70% (Continuous)</span>';
      }} else if (mode === 'slope') {{
        legendTitle.textContent = 'Terrain Slope (Degrees)';
        legendGrad.style.background = 'linear-gradient(to right, #10b981, #f59e0b, #ef4444)';
        legendLabels.innerHTML = '<span>0° (Coast)</span><span>12° (Moderate)</span><span>25°+ (Steep Telemly)</span>';
      }}
      requestRedraw();
    }}

    function setViewpoint(x, z, targetZoom) {{
      panX = window.innerWidth / 2 - targetZoom * (x * cosA - z * sinA);
      panY = window.innerHeight / 2 - targetZoom * (x * cosA * ySkew + z * sinA * ySkew);
      zoom = targetZoom;
      requestRedraw();
    }}

    resize();
  </script>
</body>
</html>
"""

    out_html_path.write_text(html_content, encoding="utf-8")
    print(f"Canvas 2.5D viewer generated successfully at: {out_html_path}")
    print(f"File size: {out_html_path.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    build_canvas_25d()
