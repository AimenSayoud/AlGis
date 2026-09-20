"""Generate a standalone, zero-worker Three.js 3D viewer for ALGER-3D.

Builds pure client-side WebGL meshes on the main thread using local Three.js assets.
Runs with 100% reliability on file:/// without Web Worker or CORS restrictions.
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path


def build_threejs_viewer():
    repo_root = Path(__file__).resolve().parent.parent
    gpkg_path = repo_root / "gis" / "ALGER3D_Showcase.gpkg"
    geojson_path = repo_root / "data" / "03_outputs" / "web" / "buildings.geojson"
    out_html_path = repo_root / "gis" / "alger3d_threejs.html"

    # 1. Load attributes from GPKG
    con = sqlite3.connect(gpkg_path)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur.execute("""
        SELECT bid, area_m2, compactness, shared_wall_ratio, w_gap, district,
               z_base, z_roof, ground_range, slope_deg, h_ob25d, h_gba, h_glo_nd,
               h_ens, h_sd, n_src, render_h, roof_hex, dh_2016_2023, flag_growth,
               flag_basement_exceeded, flag_merged_block
        FROM alger3d_buildings
    """)
    attr_map = {row["bid"]: dict(row) for row in cur.fetchall()}
    con.close()

    # 2. Load GeoJSON
    gj = json.loads(geojson_path.read_text(encoding="utf-8"))

    # Reference center for metric local coordinate system
    c_lng = 3.055666
    c_lat = 36.783172
    m_per_deg_lat = 110980.0
    m_per_deg_lng = 111320.0 * math.cos(math.radians(c_lat))

    # Min ground elevation in dataset to ground the model
    all_z_base = [
        attr_map[feat["properties"]["bid"]]["z_base"]
        for feat in gj["features"]
        if feat["properties"].get("bid") in attr_map
        and attr_map[feat["properties"]["bid"]].get("z_base") is not None
    ]
    z_min_base = min(all_z_base) if all_z_base else 0.0

    buildings_data = []

    for feat in gj["features"]:
        bid = feat["properties"].get("bid")
        if not bid or bid not in attr_map:
            continue
        attrs = attr_map[bid]
        geom = feat["geometry"]
        coords = geom["coordinates"]

        # Handle Polygon and MultiPolygon
        if geom["type"] == "Polygon":
            exterior = coords[0]
            interiors = coords[1:]
        elif geom["type"] == "MultiPolygon":
            exterior = coords[0][0]
            interiors = coords[0][1:]
        else:
            continue

        # Convert exterior to local metric (X = East, Z = South)
        pts = []
        for lon, lat in exterior:
            x = (lon - c_lng) * m_per_deg_lng
            z = -(lat - c_lat) * m_per_deg_lat  # -Z is North in Three.js
            pts.append([round(x, 2), round(z, 2)])

        holes = []
        for interior in interiors:
            h_pts = []
            for lon, lat in interior:
                hx = (lon - c_lng) * m_per_deg_lng
                hz = -(lat - c_lat) * m_per_deg_lat
                h_pts.append([round(hx, 2), round(hz, 2)])
            if len(h_pts) >= 3:
                holes.append(h_pts)

        h = float(attrs.get("render_h") or attrs.get("h_ens") or 10.0)
        z_base = float(attrs.get("z_base") or 0.0)
        y_ground = z_base - z_min_base

        buildings_data.append(
            {
                "bid": bid,
                "district": attrs.get("district") or "algiers",
                "pts": pts,
                "holes": holes,
                "h": round(h, 2),
                "h_ens": round(float(attrs.get("h_ens") or h), 2),
                "h_sd": round(float(attrs["h_sd"]), 2) if attrs.get("h_sd") is not None else None,
                "y": round(y_ground, 2),
                "z_roof": round(float(attrs.get("z_roof") or (z_base + h)), 2),
                "z_base": round(z_base, 2),
                "slope": round(float(attrs.get("slope_deg") or 0), 1),
                "roof_hex": attrs.get("roof_hex") or "#b79170",
                "shared": round(float(attrs.get("shared_wall_ratio") or 0), 2),
                "w_gap": round(float(attrs.get("w_gap") or 0), 1),
                "area": round(float(attrs.get("area_m2") or 0), 1),
                "dh": round(float(attrs["dh_2016_2023"]), 2)
                if attrs.get("dh_2016_2023") is not None
                else None,
                "growth": int(attrs.get("flag_growth") or 0),
            }
        )

    payload_json = json.dumps(buildings_data, separators=(",", ":"))

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ALGER-3D — Pure WebGL 3D Architectural Explorer</title>
  <script src="./three.min.js"></script>
  <script src="./OrbitControls.js"></script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: #090d16; color: #e2e8f0; overflow: hidden; height: 100vh;
    }}
    #webgl-canvas {{ position: absolute; top: 0; left: 0; width: 100vw; height: 100vh; display: block; }}

    /* UI Overlay Header */
    .header-bar {{
      position: absolute; top: 16px; left: 16px; z-index: 10;
      background: rgba(15, 23, 42, 0.92); backdrop-filter: blur(14px);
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
    .kpi-pill b {{ color: #f8fafc; }}

    /* Right Control Panel */
    .control-panel {{
      position: absolute; top: 16px; right: 16px; z-index: 10;
      background: rgba(15, 23, 42, 0.92); backdrop-filter: blur(14px);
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

  <canvas id="webgl-canvas"></canvas>

  <div class="header-bar">
    <h1>🏛️ ALGER-3D WebGL Model (Three.js)</h1>
    <p>Pure client-side 3D volumetric extrusion directly rendered on WebGL. No Web Workers, 100% offline & local.</p>
    <div class="kpi-row">
      <div class="kpi-pill">Buildings: <b>2,544</b></div>
      <div class="kpi-pill">Terrain Base: <b>FABDEM</b></div>
      <div class="kpi-pill">Engine: <b>Three.js WebGL</b></div>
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
        <button class="btn-fly" onclick="setViewpoint(250, 180, -350, 200, 20, -100)">🕌 Casbah Citadel & Medina</button>
        <button class="btn-fly" onclick="setViewpoint(-300, 220, 800, -250, 10, 600)">🌊 Bab El Oued Waterfront</button>
        <button class="btn-fly" onclick="setViewpoint(-150, 260, -1100, -120, 80, -850)">🏔️ Telemly Steep Slopes</button>
        <button class="btn-fly" onclick="setViewpoint(1200, 950, 400, 0, 40, 0)">🌅 Panoramic Overview</button>
      </div>
    </div>

    <div class="panel-section" style="margin-bottom: 0;">
      <div class="panel-title">Sun Altitude</div>
      <input type="range" min="15" max="85" value="50" style="width: 100%; cursor: pointer;" oninput="updateSun(parseFloat(this.value))">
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
    Left Click + Drag to Orbit • Right Click + Drag to Pan • Scroll to Zoom • Click any building
  </div>

  <script>
    const BUILDINGS = {payload_json};

    // Scene, Camera, Renderer
    const canvas = document.getElementById('webgl-canvas');
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x090d16);
    scene.fog = new THREE.FogExp2(0x090d16, 0.00035);

    const camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 1, 15000);
    camera.position.set(700, 550, 450);

    const renderer = new THREE.WebGLRenderer({{ canvas: canvas, antialias: true, powerPreference: "high-performance" }});
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    const controls = new THREE.OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.06;
    controls.target.set(0, 30, 0);
    controls.maxPolarAngle = Math.PI / 2.05; // don't go below ground

    // Lighting
    const ambientLight = new THREE.AmbientLight(0xdce7f5, 0.7);
    scene.add(ambientLight);

    const sunLight = new THREE.DirectionalLight(0xfff6e6, 1.3);
    sunLight.position.set(600, 900, 400);
    sunLight.castShadow = true;
    sunLight.shadow.mapSize.width = 2048;
    sunLight.shadow.mapSize.height = 2048;
    sunLight.shadow.camera.near = 100;
    sunLight.shadow.camera.far = 3000;
    const d = 1200;
    sunLight.shadow.camera.left = -d;
    sunLight.shadow.camera.right = d;
    sunLight.shadow.camera.top = d;
    sunLight.shadow.camera.bottom = -d;
    sunLight.shadow.bias = -0.0005;
    scene.add(sunLight);

    // Ground Grid & Base Plane
    const groundGeo = new THREE.PlaneGeometry(8000, 8000);
    const groundMat = new THREE.MeshLambertMaterial({{ color: 0x070a10 }});
    const ground = new THREE.Mesh(groundGeo, groundMat);
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -0.5;
    ground.receiveShadow = true;
    scene.add(ground);

    const grid = new THREE.GridHelper(3000, 60, 0x1e293b, 0x0f172a);
    grid.position.y = 0;
    scene.add(grid);

    // Color Interpolator
    function getViridisColor(val, minVal, maxVal) {{
      const t = Math.max(0, Math.min(1, (val - minVal) / (maxVal - minVal)));
      const colors = [
        {{ t: 0.0, r: 0.99, g: 0.90, b: 0.14 }}, // #fde725
        {{ t: 0.25, r: 0.37, g: 0.79, b: 0.38 }}, // #5ec962
        {{ t: 0.5, r: 0.13, g: 0.57, b: 0.55 }}, // #21918c
        {{ t: 0.75, r: 0.23, g: 0.32, b: 0.54 }}, // #3b528b
        {{ t: 1.0, r: 0.27, g: 0.00, b: 0.33 }}  // #440154
      ];
      for (let i = 0; i < colors.length - 1; i++) {{
        if (t >= colors[i].t && t <= colors[i+1].t) {{
          const localT = (t - colors[i].t) / (colors[i+1].t - colors[i].t);
          const r = colors[i].r + (colors[i+1].r - colors[i].r) * localT;
          const g = colors[i].g + (colors[i+1].g - colors[i].g) * localT;
          const b = colors[i].b + (colors[i+1].b - colors[i].b) * localT;
          return new THREE.Color(r, g, b);
        }}
      }}
      return new THREE.Color(0.27, 0.0, 0.33);
    }}

    // Build 3D Meshes
    const buildingMeshes = [];
    const buildingMap = new Map();

    BUILDINGS.forEach((b) => {{
      if (!b.pts || b.pts.length < 3) return;

      const shape = new THREE.Shape();
      shape.moveTo(b.pts[0][0], b.pts[0][1]);
      for (let i = 1; i < b.pts.length; i++) {{
        shape.lineTo(b.pts[i][0], b.pts[i][1]);
      }}
      shape.closePath();

      if (b.holes && b.holes.length > 0) {{
        b.holes.forEach((hPts) => {{
          if (hPts.length < 3) return;
          const holePath = new THREE.Path();
          holePath.moveTo(hPts[0][0], hPts[0][1]);
          for (let i = 1; i < hPts.length; i++) {{
            holePath.lineTo(hPts[i][0], hPts[i][1]);
          }}
          holePath.closePath();
          shape.holes.push(holePath);
        }});
      }}

      const extrudeSettings = {{
        depth: Math.max(2.5, b.h),
        bevelEnabled: false
      }};

      const geom = new THREE.ExtrudeGeometry(shape, extrudeSettings);
      geom.rotateX(Math.PI / 2); // align Z to Y vertical extrusion

      const color = getViridisColor(b.h_ens, 3, 38);
      const mat = new THREE.MeshLambertMaterial({{
        color: color,
        polygonOffset: true,
        polygonOffsetFactor: 1,
        polygonOffsetUnits: 1
      }});

      const mesh = new THREE.Mesh(geom, mat);
      // Position base at ground elevation
      mesh.position.y = b.y;
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      mesh.userData = b;

      scene.add(mesh);
      buildingMeshes.push(mesh);
      buildingMap.set(b.bid, mesh);
    }});

    // Raycaster for building inspection
    const raycaster = new THREE.Raycaster();
    const mouse = new THREE.Vector2();
    let selectedMesh = null;
    let origColor = null;

    window.addEventListener('click', (e) => {{
      mouse.x = (e.clientX / window.innerWidth) * 2 - 1;
      mouse.y = -(e.clientY / window.innerHeight) * 2 + 1;
      raycaster.setFromCamera(mouse, camera);

      const intersects = raycaster.intersectObjects(buildingMeshes);
      if (intersects.length > 0) {{
        const hit = intersects[0].object;
        selectBuilding(hit);
      }}
    }});

    function selectBuilding(mesh) {{
      if (selectedMesh && origColor) {{
        selectedMesh.material.color.copy(origColor);
      }}
      selectedMesh = mesh;
      origColor = mesh.material.color.clone();
      mesh.material.color.setHex(0x38bdf8); // highlight cyan

      showInspector(mesh.userData);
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
      if (selectedMesh && origColor) {{
        selectedMesh.material.color.copy(origColor);
      }}
      selectedMesh = null;
      document.getElementById('inspector').style.display = 'none';
    }}

    // Symbology Modes
    function setMode(mode) {{
      document.querySelectorAll('.btn-group .btn').forEach(b => b.classList.remove('active'));
      const activeBtn = document.getElementById('mode-' + mode);
      if (activeBtn) activeBtn.classList.add('active');

      const legendTitle = document.getElementById('legend-title');
      const legendGrad = document.getElementById('legend-gradient');
      const legendLabels = document.getElementById('legend-labels');

      buildingMeshes.forEach(mesh => {{
        const b = mesh.userData;
        if (mode === 'height') {{
          mesh.material.color.copy(getViridisColor(b.h_ens, 3, 38));
        }} else if (mode === 'roof') {{
          mesh.material.color.setStyle(b.roof_hex || '#c4b5a0');
        }} else if (mode === 'morpho') {{
          const t = Math.max(0, Math.min(1, b.shared / 0.8));
          const col = new THREE.Color().setHSL(0.5 - 0.5 * t, 0.9, 0.5);
          mesh.material.color.copy(col);
        }} else if (mode === 'slope') {{
          const t = Math.max(0, Math.min(1, b.slope / 25));
          const col = new THREE.Color().setHSL(0.35 - 0.35 * t, 0.85, 0.5);
          mesh.material.color.copy(col);
        }}
      }});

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
    }}

    // Camera Flight
    function setViewpoint(cx, cy, cz, tx, ty, tz) {{
      gsapAnimate(camera.position, {{ x: cx, y: cy, z: cz }}, 1500);
      gsapAnimate(controls.target, {{ x: tx, y: ty, z: tz }}, 1500);
    }}

    function gsapAnimate(obj, target, duration) {{
      const startX = obj.x, startY = obj.y, startZ = obj.z;
      const startTime = performance.now();
      function step() {{
        const elapsed = performance.now() - startTime;
        const progress = Math.min(1, elapsed / duration);
        const ease = 0.5 - Math.cos(progress * Math.PI) / 2;
        obj.x = startX + (target.x - startX) * ease;
        obj.y = startY + (target.y - startY) * ease;
        obj.z = startZ + (target.z - startZ) * ease;
        if (progress < 1) {{
          requestAnimationFrame(step);
        }}
      }}
      step();
    }}

    function updateSun(val) {{
      const rad = val * Math.PI / 180;
      sunLight.position.set(800 * Math.cos(rad), 900 * Math.sin(rad), 400);
    }}

    // Responsive Resizing
    window.addEventListener('resize', () => {{
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    }});

    // Render Loop
    function animate() {{
      requestAnimationFrame(animate);
      controls.update();
      renderer.render(scene, camera);
    }}
    animate();
  </script>
</body>
</html>
"""

    out_html_path.write_text(html_content, encoding="utf-8")
    print(f"Three.js 3D viewer generated successfully at: {out_html_path}")
    print(f"File size: {out_html_path.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    build_threejs_viewer()
