'use client';

import { useState } from 'react';

const SECTORS = [
  {
    id: 'beo',
    name: 'Bab El Oued',
    buildings: 287,
    share: '10.9%',
    fabric: 'Coastal Regular Urban Grid',
    relief: 'Low coastal elevation transitioning into foothill slopes',
    challenge:
      'Mixed mid-rise apartment blocks adjacent to open coastal avenues; global coarse-grid models smear building edges into road corridors.',
    barX: 60,
    elevY: 132,
  },
  {
    id: 'casbah',
    name: 'Casbah',
    buildings: 1531,
    share: '57.9%',
    fabric: 'Dense Historic Mediterranean Medina',
    relief: 'Steep, tightly stepped hillside terraces',
    challenge:
      'Extreme building packing, narrow alleys (<3 m), and stepped roofs cause coarse spaceborne DEMs and global height rasters to conflate terrain slope with roof elevation.',
    barX: 215,
    elevY: 74,
  },
  {
    id: 'telemly',
    name: 'Telemly',
    buildings: 827,
    share: '31.3%',
    fabric: 'Terraced Mid-to-Upper Hillside',
    relief: 'Steep escarpment with retaining walls and multi-level streets',
    challenge:
      'Buildings anchored across steep vertical drops exhibit different facade heights uphill vs downhill, exposing vertical datum and DTM-vs-DSM separation errors.',
    barX: 370,
    elevY: 42,
  },
] as const;

export function InteractiveLab() {
  const [activeId, setActiveId] = useState<(typeof SECTORS)[number]['id']>('casbah');
  const active = SECTORS.find((s) => s.id === activeId) ?? SECTORS[1];

  return (
    <div className="lab-card">
      <div className="lab-tabs" role="group" aria-label="Algiers transect urban sectors">
        {SECTORS.map((s) => (
          <button
            key={s.id}
            type="button"
            className={`lab-tab ${activeId === s.id ? 'active' : ''}`}
            onClick={() => setActiveId(s.id)}
          >
            {s.name} ({s.buildings.toLocaleString()} bldgs)
          </button>
        ))}
      </div>

      <div className="lab-grid">
        {/* Stylized Coastal-to-Hillside Transect Elevation Schematic */}
        <div className="lab-panel">
          <svg viewBox="0 0 460 190" style={{ width: '100%', height: 'auto', display: 'block' }} role="img" aria-label="Bab El Oued to Casbah to Telemly topographic transect">
            {/* Sea level baseline */}
            <line x1="16" y1="158" x2="444" y2="158" stroke="var(--border-strong)" strokeDasharray="4 4" />
            <text x="20" y="176" className="svg-sub">MEDITERRANEAN SEA LEVEL (EGM2008 DATUM)</text>

            {/* Terrain hillside slope */}
            <path
              d="M 16 154 L 118 144 L 178 108 L 286 78 L 355 54 L 444 38 L 444 158 L 16 158 Z"
              fill="var(--accent-soft)"
              stroke="var(--accent)"
              strokeWidth="1.8"
            />

            {/* Building clusters along the transect */}
            {SECTORS.map((s) => {
              const isSelected = s.id === activeId;
              const bars = s.id === 'casbah' ? 9 : s.id === 'telemly' ? 6 : 4;
              return (
                <g
                  key={s.id}
                  onClick={() => setActiveId(s.id)}
                  style={{ cursor: 'pointer' }}
                >
                  {Array.from({ length: bars }).map((_, idx) => {
                    const bx = s.barX - (bars * 9) / 2 + idx * 10;
                    const bh = 16 + ((idx * 7) % 14);
                    const by = s.elevY - bh + (idx % 2) * 3;
                    return (
                      <rect
                        key={idx}
                        x={bx}
                        y={by}
                        width={7.5}
                        height={bh}
                        rx="1"
                        fill={isSelected ? 'var(--accent)' : 'var(--ink-muted)'}
                        opacity={isSelected ? 0.95 : 0.4}
                      />
                    );
                  })}
                  <text
                    x={s.barX}
                    y={18}
                    textAnchor="middle"
                    className={isSelected ? 'svg-kicker-accent' : 'svg-kicker'}
                  >
                    {s.name.toUpperCase()}
                  </text>
                </g>
              );
            })}
          </svg>

          <div className="lab-kv-grid">
            <div className="lab-kv">
              <span>Sector Footprints</span>
              <strong>{active.buildings.toLocaleString()}</strong>
            </div>
            <div className="lab-kv">
              <span>Share of Transect</span>
              <strong>{active.share}</strong>
            </div>
            <div className="lab-kv">
              <span>Total Transect</span>
              <strong>1.893 km²</strong>
            </div>
          </div>
        </div>

        <div className="lab-panel">
          <p className="eyebrow" style={{ marginBottom: '0.35rem' }}>
            URBAN MORPHOLOGY // {active.name.toUpperCase()}
          </p>
          <h3 className="panel-heading" style={{ marginBottom: '0.45rem' }}>
            {active.fabric}
          </h3>
          <p className="body-prose" style={{ marginBottom: '0.85rem' }}>
            <strong>Terrain profile:</strong> {active.relief}.
          </p>
          <div style={{ padding: '0.8rem 0.95rem', borderRadius: '6px', background: 'var(--surface)', border: '1px solid var(--border)' }}>
            <span style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--signal)', fontWeight: 600, marginBottom: '0.25rem' }}>
              DIAGNOSTIC HEIGHT-MODEL FAILURE MODE
            </span>
            <p className="body-prose" style={{ fontSize: '0.87rem' }}>
              {active.challenge}
            </p>
          </div>
          <p className="muted-copy" style={{ fontSize: '0.8rem', marginTop: '0.85rem' }}>
            All 2,645 LoD1 footprints are validated against strict CRS/EGM2008 vertical datum rules and exported to CityJSON &amp; PMTiles (`make p7 p8`).
          </p>
        </div>
      </div>
    </div>
  );
}
