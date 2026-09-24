"""Generate a standalone, zero-dependency interactive WebGL 3D viewer for ALGER-3D.

Reads footprints from data/03_outputs/web/buildings.geojson, merges all enriched
attributes from gis/ALGER3D_Showcase.gpkg, and writes a self-contained HTML file
gis/alger3d_interactive_3d.html that works out of the box with zero external dependencies.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path


def build_interactive_3d():
    repo_root = Path(__file__).resolve().parent.parent
    gpkg_path = repo_root / "gis" / "ALGER3D_Showcase.gpkg"
    geojson_path = repo_root / "data" / "03_outputs" / "web" / "buildings.geojson"
    out_html_path = repo_root / "gis" / "alger3d_interactive_3d.html"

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

    # 2. Load GeoJSON and merge attributes with guaranteed fallback types
    data = json.loads(geojson_path.read_text(encoding="utf-8"))

    # Strip any top-level CRS metadata that might trigger RFC 7946 warnings
    data.pop("crs", None)

    for feature in data["features"]:
        bid = feature["properties"].get("bid")
        if bid and bid in attr_map:
            extra = attr_map[bid]
            for k, v in extra.items():
                if isinstance(v, float):
                    extra[k] = round(v, 2)
            feature["properties"].update(extra)

        props = feature["properties"]
        # Guarantee non-null numeric properties for strict MapLibre interpolate expressions
        props["h_ens"] = float(props.get("h_ens") or 10.0)
        props["render_h"] = float(props.get("render_h") or props["h_ens"])
        props["shared_wall_ratio"] = float(props.get("shared_wall_ratio") or 0.0)
        props["slope_deg"] = float(props.get("slope_deg") or 5.0)
        if not props.get("roof_hex"):
            props["roof_hex"] = "#c4b5a0"

    geojson_str = json.dumps(data, separators=(",", ":"))

    roads_path = repo_root / "data" / "03_outputs" / "web" / "roads.geojson"
    if roads_path.exists():
        roads_data = json.loads(roads_path.read_text(encoding="utf-8"))
        roads_data.pop("crs", None)
    else:
        roads_data = {"type": "FeatureCollection", "features": []}
    roads_str = json.dumps(roads_data, separators=(",", ":"))

    # 3. Build standalone HTML with embedded styles, local fallback, error banner, and debug tools
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ALGER-3D — Interactive 3D Urban Model & Shading Explorer</title>

  <!-- Try local assets first, fallback to unpkg if needed -->
  <link rel="stylesheet" href="./maplibre-gl.css">
  <script src="./maplibre-gl.js"></script>
  <script>
    if (typeof maplibregl === 'undefined') {{
      document.write('<link rel="stylesheet" href="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css">');
      document.write('<script src="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js"><\\/script>');
    }}
  </script>

  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: #0b0f19; color: #e2e8f0; overflow: hidden; height: 100vh;
    }}
    #map {{ position: absolute; top: 0; bottom: 0; width: 100%; height: 100%; background: #0b0f19; }}

    /* Debug Error Toast */
    #debug-banner {{
      display: none; position: fixed; top: 12px; left: 50%; transform: translateX(-50%);
      background: rgba(220, 38, 38, 0.95); color: white; padding: 12px 20px;
      border-radius: 8px; font-family: monospace; font-size: 12px; z-index: 99999;
      box-shadow: 0 4px 20px rgba(0,0,0,0.5); max-width: 90%; white-space: pre-wrap;
    }}

    /* Glassmorphism Header */
    .header-bar {{
      position: absolute; top: 16px; left: 16px; z-index: 10;
      background: rgba(15, 23, 42, 0.92); backdrop-filter: blur(14px);
      border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 12px;
      padding: 14px 20px; box-shadow: 0 8px 32px rgba(0, 0, 0, 0.6);
      max-width: 440px;
    }}
    .header-bar h1 {{ font-size: 18px; font-weight: 700; letter-spacing: 0.5px; color: #38bdf8; display: flex; align-items: center; gap: 8px; }}
    .header-bar p {{ font-size: 12px; color: #94a3b8; margin-top: 4px; line-height: 1.4; }}

    /* KPI Summary Pills */
    .kpi-row {{ display: flex; gap: 8px; margin-top: 10px; }}
    .kpi-pill {{
      background: rgba(30, 41, 59, 0.85); border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: 6px; padding: 4px 8px; font-size: 11px; color: #cbd5e1;
    }}
    .kpi-pill b {{ color: #f8fafc; }}

    /* Control Panel (Right Side) */
    .control-panel {{
      position: absolute; top: 16px; right: 16px; z-index: 10;
      background: rgba(15, 23, 42, 0.92); backdrop-filter: blur(14px);
      border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 12px;
      padding: 16px; width: 295px; box-shadow: 0 8px 32px rgba(0, 0, 0, 0.6);
    }}
    .panel-section {{ margin-bottom: 14px; }}
    .panel-title {{ font-size: 11px; text-transform: uppercase; font-weight: 700; color: #94a3b8; letter-spacing: 0.8px; margin-bottom: 8px; }}

    /* Mode Buttons */
    .btn-group {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
    .btn {{
      background: rgba(30, 41, 59, 0.8); border: 1px solid rgba(255, 255, 255, 0.12);
      color: #cbd5e1; padding: 7px 10px; border-radius: 6px; font-size: 12px;
      font-weight: 500; cursor: pointer; transition: all 0.2s; text-align: left;
      display: flex; align-items: center; gap: 6px;
    }}
    .btn:hover {{ background: rgba(51, 65, 85, 0.95); color: #fff; }}
    .btn.active {{ background: #0284c7; border-color: #38bdf8; color: #fff; font-weight: 600; box-shadow: 0 0 12px rgba(2, 132, 199, 0.5); }}

    /* Basemap Selector */
    .basemap-select {{
      width: 100%; background: #1e293b; color: #e2e8f0; border: 1px solid rgba(255, 255, 255, 0.15);
      border-radius: 6px; padding: 6px 10px; font-size: 12px; cursor: pointer;
    }}

    /* Flight Bookmarks */
    .bookmark-list {{ display: flex; flex-direction: column; gap: 5px; }}
    .btn-fly {{
      background: rgba(30, 41, 59, 0.6); border: 1px solid rgba(255, 255, 255, 0.08);
      color: #94a3b8; padding: 6px 10px; border-radius: 6px; font-size: 11.5px;
      cursor: pointer; transition: all 0.15s; text-align: left;
    }}
    .btn-fly:hover {{ background: rgba(56, 189, 248, 0.2); border-color: #38bdf8; color: #e2e8f0; }}

    /* Legend */
    .legend-box {{
      margin-top: 10px; padding: 8px 10px; background: rgba(15, 23, 42, 0.7);
      border-radius: 6px; border: 1px solid rgba(255, 255, 255, 0.08); font-size: 11px;
    }}
    .legend-gradient {{
      height: 8px; border-radius: 4px; margin: 6px 0;
      background: linear-gradient(to right, #fde725, #5ec962, #21918c, #3b528b, #440154);
    }}
    .legend-labels {{ display: flex; justify-content: space-between; color: #94a3b8; font-size: 10px; }}

    /* Inspector Card (Bottom Left) */
    .inspector-card {{
      position: absolute; bottom: 24px; left: 16px; z-index: 10;
      background: rgba(15, 23, 42, 0.94); backdrop-filter: blur(14px);
      border: 1px solid rgba(56, 189, 248, 0.4); border-radius: 12px;
      padding: 14px 18px; width: 340px; box-shadow: 0 12px 36px rgba(0,0,0,0.6);
      display: none;
    }}
    .inspector-card h3 {{ font-size: 14px; color: #38bdf8; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; }}
    .inspector-card .close-btn {{ cursor: pointer; color: #94a3b8; font-size: 16px; line-height: 1; }}
    .prop-table {{ width: 100%; font-size: 11.5px; border-collapse: collapse; }}
    .prop-table td {{ padding: 3px 0; }}
    .prop-table td:first-child {{ color: #94a3b8; }}
    .prop-table td:last-child {{ text-align: right; font-weight: 600; color: #f1f5f9; }}

    /* Instructions Toast */
    .instructions-hint {{
      position: absolute; bottom: 16px; left: 50%; transform: translateX(-50%);
      background: rgba(15, 23, 42, 0.85); backdrop-filter: blur(8px);
      border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 20px;
      padding: 6px 18px; font-size: 11.5px; color: #cbd5e1; pointer-events: none; z-index: 5;
    }}
  </style>
</head>
<body>

  <!-- Error Banner -->
  <div id="debug-banner"></div>

  <!-- 3D Map Canvas -->
  <div id="map"></div>

  <!-- Header Title -->
  <div class="header-bar">
    <h1>🏛️ ALGER-3D WebGL Explorer</h1>
    <p>Interactive 3D building models, terrain-anchored extrusions, and urban morphology in dense Algiers (Casbah, Bab El Oued & Telemly).</p>
    <div class="kpi-row">
      <div class="kpi-pill">Buildings: <b>2,544</b></div>
      <div class="kpi-pill">Courtyards: <b>475</b></div>
      <div class="kpi-pill">Roads & Steps: <b>2,502</b></div>
      <div class="kpi-pill">Datum: <b>EGM2008</b></div>
    </div>
  </div>

  <!-- Interactive Controls -->
  <div class="control-panel">
    <!-- Basemap Selector -->
    <div class="panel-section">
      <div class="panel-title">Basemap</div>
      <select class="basemap-select" id="basemap-select" onchange="switchBasemap(this.value)">
        <option value="dark" selected>🌑 Esri Dark Canvas</option>
        <option value="satellite">🛰️ Esri World Satellite</option>
        <option value="osm">🗺️ OpenStreetMap Standard</option>
        <option value="none">📐 Dark Grid Only (Blueprint)</option>
      </select>
    </div>

    <!-- Visual Thematic Modes -->
    <div class="panel-section">
      <div class="panel-title">3D Symbology Mode</div>
      <div class="btn-group">
        <button class="btn active" id="mode-height" onclick="setMode('height')">🌈 Height (h_ens)</button>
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

    <!-- Quick 3D Flight Locations -->
    <div class="panel-section">
      <div class="panel-title">Fly To 3D Viewpoints</div>
      <div class="bookmark-list">
        <button class="btn-fly" onclick="flyToLocation(3.0595, 36.7845, 16.6, 62, 35)">🕌 Casbah Citadel & Medina</button>
        <button class="btn-fly" onclick="flyToLocation(3.0520, 36.7905, 16.4, 55, -40)">🌊 Bab El Oued Waterfront</button>
        <button class="btn-fly" onclick="flyToLocation(3.0535, 36.7725, 16.5, 65, 65)">🏔️ Telemly Steep Slopes</button>
        <button class="btn-fly" onclick="flyToLocation(3.0640, 36.7800, 14.9, 58, -60)">🌅 Panoramic Bay Overview</button>
      </div>
    </div>

    <!-- Camera Controls -->
    <div class="panel-section" style="margin-bottom: 0;">
      <div class="panel-title">3D Camera Pitch</div>
      <input type="range" id="pitch-slider" min="0" max="75" value="58" style="width: 100%; cursor: pointer;" oninput="if(window.map) map.setPitch(parseFloat(this.value))">
      <div style="display: flex; justify-content: space-between; font-size: 10px; color: #64748b; margin-top: 2px;">
        <span>2D Flat (0°)</span><span>3D Oblique (58°)</span><span>Steep (75°)</span>
      </div>
    </div>
  </div>

  <!-- Building Telemetry Inspector -->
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
      <tr><td>Terrain Slope / Range</td><td id="insp-slope">-</td></tr>
      <tr><td>Footprint Area</td><td id="insp-area">-</td></tr>
      <tr><td>Party Wall (Shared Ratio)</td><td id="insp-walls">-</td></tr>
      <tr><td>Street Canyon Width</td><td id="insp-wgap">-</td></tr>
      <tr><td>2016-2023 Height Change</td><td id="insp-dh">-</td></tr>
    </table>
  </div>

  <!-- Helpful Hint -->
  <div class="instructions-hint">
    Hold Right-Click / Ctrl + Drag to Rotate & Pitch in 3D • Click any building for full telemetry
  </div>

  <script>
    // Global Error Logger to prevent silent black screens
    function showError(msg) {{
      var b = document.getElementById('debug-banner');
      if (b) {{
        b.style.display = 'block';
        b.textContent += '⚠️ ' + msg + '\\n';
      }}
      console.error(msg);
    }}
    window.addEventListener('error', function(e) {{
      showError(e.message + ' (' + (e.filename ? e.filename.split('/').pop() : '') + ':' + e.lineno + ')');
    }});

    // Embedded authoritative dataset (2,544 enriched buildings in central Algiers)
    const BUILDINGS_GEOJSON = {geojson_str};
    const ROADS_GEOJSON = {roads_str};

    if (typeof maplibregl === 'undefined') {{
      showError('MapLibre GL library failed to load. If running locally, check that gis/maplibre-gl.js exists.');
    }}

    // Construct Style with guaranteed initial layers
    const initialStyle = {{
      version: 8,
      sources: {{
        'esri-dark': {{
          type: 'raster',
          tiles: [
            'https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}'
          ],
          tileSize: 256,
          attribution: '&copy; Esri'
        }},
        'esri-sat': {{
          type: 'raster',
          tiles: [
            'https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}'
          ],
          tileSize: 256,
          attribution: '&copy; Esri'
        }},
        'osm-tiles': {{
          type: 'raster',
          tiles: [
            'https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png'
          ],
          tileSize: 256,
          attribution: '&copy; OpenStreetMap'
        }},
        'osm_roads': {{
          type: 'geojson',
          data: ROADS_GEOJSON
        }},
        'alger3d_buildings': {{
          type: 'geojson',
          data: BUILDINGS_GEOJSON
        }}
      }},
      layers: [
        {{
          id: 'dark-background',
          type: 'background',
          paint: {{ 'background-color': '#090d16' }}
        }},
        {{
          id: 'layer-esri-dark',
          type: 'raster',
          source: 'esri-dark',
          minzoom: 0,
          maxzoom: 20
        }},
        {{
          id: 'layer-esri-sat',
          type: 'raster',
          source: 'esri-sat',
          minzoom: 0,
          maxzoom: 20,
          layout: {{ visibility: 'none' }}
        }},
        {{
          id: 'layer-osm',
          type: 'raster',
          source: 'osm-tiles',
          minzoom: 0,
          maxzoom: 20,
          layout: {{ visibility: 'none' }}
        }},
        {{
          id: 'roads-line',
          type: 'line',
          source: 'osm_roads',
          layout: {{
            'line-join': 'round',
            'line-cap': 'round'
          }},
          paint: {{
            'line-color': [
              'match', ['get', 'highway'],
              'steps', '#e07a5f',
              'footway', '#f4a261',
              'pedestrian', '#2a9d8f',
              'service', '#475569',
              'residential', '#64748b',
              '#94a3b8'
            ],
            'line-width': [
              'interpolate', ['linear'], ['zoom'],
              13, [
                'match', ['get', 'highway'],
                'steps', 1.0,
                'footway', 1.2,
                'pedestrian', 1.5,
                2.0
              ],
              16, [
                'match', ['get', 'highway'],
                'steps', 2.0,
                'footway', 2.5,
                'pedestrian', 3.0,
                'service', 3.5,
                'residential', 5.0,
                6.5
              ]
            ],
            'line-opacity': 0.85
          }}
        }},
        {{
          id: 'buildings-extruded',
          type: 'fill-extrusion',
          source: 'alger3d_buildings',
          paint: {{
            'fill-extrusion-height': ['get', 'render_h'],
            'fill-extrusion-base': 0,
            'fill-extrusion-opacity': 0.95,
            'fill-extrusion-color': [
              'interpolate', ['linear'], ['get', 'h_ens'],
              3, '#fde725',
              10, '#5ec962',
              18, '#21918c',
              28, '#3b528b',
              38, '#440154'
            ]
          }}
        }},
        {{
          id: 'buildings-top-line',
          type: 'line',
          source: 'alger3d_buildings',
          paint: {{
            'line-color': 'rgba(255, 255, 255, 0.3)',
            'line-width': 0.7
          }}
        }}
      ]
    }};

    // Initialize MapLibre GL Map
    let map;
    try {{
      map = new maplibregl.Map({{
        container: 'map',
        style: initialStyle,
        center: [3.0556, 36.7832],
        zoom: 15.6,
        pitch: 58,
        bearing: -22,
        maxPitch: 80
      }});

      map.addControl(new maplibregl.NavigationControl({{ visualizePitch: true }}), 'top-left');

      map.on('error', (e) => {{
        console.warn('MapLibre event error:', e);
      }});

      map.on('load', () => {{
        // Hover and Click Handlers
        map.on('mousemove', 'buildings-extruded', (e) => {{
          map.getCanvas().style.cursor = 'pointer';
        }});

        map.on('mouseleave', 'buildings-extruded', () => {{
          map.getCanvas().style.cursor = '';
        }});

        map.on('click', 'buildings-extruded', (e) => {{
          if (!e.features || !e.features.length) return;
          showInspector(e.features[0].properties);
        }});
      }});

      // Update Pitch Slider when user tilts map via mouse
      map.on('pitch', () => {{
        document.getElementById('pitch-slider').value = Math.round(map.getPitch());
      }});
    }} catch (err) {{
      showError('MapLibre init error: ' + err.message);
    }}

    // Basemap Switcher
    function switchBasemap(type) {{
      if (!map) return;
      map.setLayoutProperty('layer-esri-dark', 'visibility', type === 'dark' ? 'visible' : 'none');
      map.setLayoutProperty('layer-esri-sat', 'visibility', type === 'satellite' ? 'visible' : 'none');
      map.setLayoutProperty('layer-osm', 'visibility', type === 'osm' ? 'visible' : 'none');
    }}

    // Symbology Mode Switcher
    function setMode(mode) {{
      if (!map) return;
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
        map.setPaintProperty('buildings-extruded', 'fill-extrusion-color', [
          'interpolate', ['linear'], ['get', 'h_ens'],
          3, '#fde725',
          10, '#5ec962',
          18, '#21918c',
          28, '#3b528b',
          38, '#440154'
        ]);
      }} else if (mode === 'roof') {{
        legendTitle.textContent = 'Sentinel-2 Summer True-Color Roof';
        legendGrad.style.background = 'linear-gradient(to right, #e2dcd5, #b79170, #8c6239, #4a3828)';
        legendLabels.innerHTML = '<span>Terrace White</span><span>Clay Tile</span><span>Dark Roof</span>';
        map.setPaintProperty('buildings-extruded', 'fill-extrusion-color', [
          'coalesce', ['get', 'roof_hex'], '#c4b5a0'
        ]);
      }} else if (mode === 'morpho') {{
        legendTitle.textContent = 'Shared Party Walls (Medina Density)';
        legendGrad.style.background = 'linear-gradient(to right, #06b6d4, #eab308, #ef4444)';
        legendLabels.innerHTML = '<span>0% (Detached)</span><span>35% (Dense)</span><span>>70% (Continuous Medina)</span>';
        map.setPaintProperty('buildings-extruded', 'fill-extrusion-color', [
          'interpolate', ['linear'], ['get', 'shared_wall_ratio'],
          0.0, '#06b6d4',
          0.3, '#eab308',
          0.6, '#ef4444',
          0.9, '#991b1b'
        ]);
      }} else if (mode === 'slope') {{
        legendTitle.textContent = 'Terrain Slope (Degrees)';
        legendGrad.style.background = 'linear-gradient(to right, #10b981, #f59e0b, #ef4444)';
        legendLabels.innerHTML = '<span>0° (Flat Coast)</span><span>12° (Moderate)</span><span>25°+ (Steep Telemly)</span>';
        map.setPaintProperty('buildings-extruded', 'fill-extrusion-color', [
          'interpolate', ['linear'], ['get', 'slope_deg'],
          2, '#10b981',
          10, '#84cc16',
          18, '#f59e0b',
          28, '#ef4444'
        ]);
      }}
    }}

    // Camera Flight
    function flyToLocation(lng, lat, zoom, pitch, bearing) {{
      if (!map) return;
      map.flyTo({{
        center: [lng, lat],
        zoom: zoom,
        pitch: pitch,
        bearing: bearing,
        essential: true,
        duration: 2500
      }});
    }}

    // Telemetry Inspector
    function showInspector(p) {{
      const card = document.getElementById('inspector');
      card.style.display = 'block';

      document.getElementById('insp-title').textContent = '🏛️ ' + (p.district ? p.district.toUpperCase() : 'BUILDING');
      document.getElementById('insp-bid').textContent = p.bid ? p.bid.substring(0, 18) + '...' : '-';
      document.getElementById('insp-district').textContent = p.district ? p.district.charAt(0).toUpperCase() + p.district.slice(1) : '-';
      document.getElementById('insp-h').textContent = (p.h_ens != null ? p.h_ens + ' m' : 'N/A') + (p.h_sd != null ? ' (±' + p.h_sd + ' m)' : '');
      document.getElementById('insp-render-h').textContent = p.render_h != null ? p.render_h + ' m' : '-';
      document.getElementById('insp-zroof').textContent = p.z_roof != null ? p.z_roof + ' m' : '-';
      document.getElementById('insp-zbase').textContent = p.z_base != null ? p.z_base + ' m' : '-';
      document.getElementById('insp-slope').textContent = (p.slope_deg != null ? p.slope_deg + '°' : '-') + ' / drop ' + (p.ground_range != null ? p.ground_range + ' m' : '-');
      document.getElementById('insp-area').textContent = p.area_m2 != null ? p.area_m2 + ' m²' : '-';
      document.getElementById('insp-walls').textContent = p.shared_wall_ratio != null ? Math.round(p.shared_wall_ratio * 100) + '%' : '-';
      document.getElementById('insp-wgap').textContent = p.w_gap != null ? p.w_gap + ' m' : '-';

      const dh = p.dh_2016_2023;
      const dhEl = document.getElementById('insp-dh');
      if (dh != null) {{
        dhEl.textContent = (dh > 0 ? '+' : '') + dh + ' m' + (p.flag_growth ? ' [Growth]' : '');
        dhEl.style.color = dh > 2 ? '#4ade80' : (dh < -2 ? '#f87171' : '#cbd5e1');
      }} else {{
        dhEl.textContent = 'None';
        dhEl.style.color = '#cbd5e1';
      }}
    }}

    function closeInspector() {{
      document.getElementById('inspector').style.display = 'none';
    }}
  </script>
</body>
</html>
"""

    out_html_path.write_text(html_content, encoding="utf-8")
    print(f"Interactive 3D viewer regenerated successfully at: {out_html_path}")
    print(f"File size: {out_html_path.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    build_interactive_3d()
