import type { ProjectConfig } from '@/types/project';

export const PROJECT: ProjectConfig = {
  slug: 'AlGis',
  name: 'ALGER-3D (AlGis)',
  badgeText: 'Open 3D Benchmark · CI Verified',
  domainKicker: 'REMOTE-ONLY 2.5D/3D RECONSTRUCTION · SPACEBORNE DIAGNOSTIC BENCHMARK',
  headline: 'Measuring where and why global satellite building-height models fail in historic Algiers.',
  summary:
    'The first open, reproducible, accuracy-assessed LoD1 3D reconstruction across a steep 1.893 km² coastal-to-hillside Algiers transect (Bab El Oued → Casbah → Telemly), built strictly from satellite archives and openly licensed imagery with zero fieldwork or drones.',
  problemStatement:
    'Google Maps shows Algiers with no 3D buildings, no Street View, and no heights. Global spaceborne height datasets cover Algeria, but they are coarse, predominantly trained outside Africa, and unvalidated on steep, dense Mediterranean medina urban fabric.',
  solutionOverview:
    'A phased Python geospatial pipeline (`alger3d`, stages `p0 → p9`) harmonising Sentinel-2, ICESat-2, InSAR, EGM2008 geoid grids, and open building footprints into accuracy-assessed CityJSON and PMTiles outputs, guarded by strict CRS/registry checks and 18 hermetic test suites across Python 3.11 & 3.12.',
  repoUrl: 'https://github.com/AimenSayoud/AlGis',
  ciBadgeUrl: 'https://github.com/AimenSayoud/AlGis/actions/workflows/ci.yml/badge.svg',
  ciRunUrl: 'https://github.com/AimenSayoud/AlGis/actions',
  licenseLabel: 'MIT License',
  hasCitation: true,
  heroMedia: {
    src: '/screenshots/alger3d-urban-form.svg',
    alt: 'AlGis 3D urban morphology analysis and interactive Leaflet/Mapbox web GIS',
    caption: '3D urban form analysis and spatial GIS explorer for Algiers',
    meta: 'Web GIS · 3D Morphology',
  },
  theme: {
    accentLight: '#1d4ed8',
    accentDark: '#60a5fa',
    accentSoftLight: '#dbeafe',
    accentSoftDark: '#172554',
    accentInkLight: '#ffffff',
    accentInkDark: '#0b1938',
    signalLight: '#c2410c',
    signalDark: '#fb923c',
  },
  metrics: [
    { label: 'Algiers Transect', value: '1.893 km²', note: 'Bab El Oued → Casbah → Telemly' },
    { label: 'Reconstructed Buildings', value: '2,645 LoD1', note: '1,531 Casbah · 827 Telemly · 287 BEO' },
    { label: 'Field Acquisition', value: 'Remote-Only', note: 'Zero drones, zero fieldwork (ADR-0003)' },
    { label: 'CI Verification', value: 'Py 3.11 & 3.12', note: 'Lint, registry sync & 18 test suites' },
  ],
  pipelineCaption:
    'Phased Makefile workflow (`make p0` → `make p9`) converting open satellite archives into validated CityJSON 3D models and diagnostic error reports.',
  pipelineStages: [
    { step: '01', title: 'Preflight & Fetch', subtitle: 'p0 – p1', detail: 'PROJ grids & Earthdata' },
    { step: '02', title: 'Harmonise', subtitle: 'p2 – p4', detail: 'CRS, footprints, EGM2008' },
    { step: '03', title: 'Heights & Audit', subtitle: 'p5 – p6', detail: 'Re-tune & diagnose error', accent: true },
    { step: '04', title: '3D Export', subtitle: 'p7 – p9', detail: 'CityJSON · PMTiles viewer' },
  ],
  modules: [
    { path: 'src/alger3d/crs.py', role: 'Strict coordinate reference system and vertical EGM2008 geoid harmonization', stack: 'PROJ · PyProj' },
    { path: 'src/alger3d/registry.py', role: 'Declarative dataset & artifact registry enforcing provenance across pipeline stages', stack: 'Python · YAML' },
    { path: 'src/alger3d/validation.py', role: 'Geometry integrity, height sanity, and diagnostic error validation rules', stack: 'GeoPandas · Shapely' },
    { path: 'docs/decisions/', role: 'Architecture Decision Records (including ADR-0003 Remote-Only Principle)', stack: 'ADRs · Markdown' },
    { path: 'Makefile & tests/', role: 'Deterministic phase orchestration (`p0`–`p9`) and 18 hermetic synthetic test suites', stack: 'Make · pytest · Ruff' },
  ],
  decisions: [
    {
      title: 'Remote-only reproducibility principle (ADR-0003)',
      rationale:
        'Every input comes strictly from public satellite archives, cloud geospatial APIs, and openly licensed street-level imagery—no private drone flights or proprietary LiDAR—so any researcher can replicate the benchmark.',
    },
    {
      title: 'Three contrasting urban morphologies in one transect',
      rationale:
        'Pairing coastal Bab El Oued (287 buildings), the steep dense historic Casbah (1,531 buildings), and terraced Telemly (827 buildings) isolates how slope and roof density drive spaceborne height-model errors.',
    },
    {
      title: 'Strict CRS, vertical datum & registry gates',
      rationale:
        'Separating `crs.py`, `registry.py`, and `validation.py` prevents silent ellipsoidal vs EGM2008 orthometric height offsets and guarantees registry sync on every CI push.',
    },
    {
      title: 'Human-in-the-loop online imagery audit (`p6a`)',
      rationale:
        'Generates a structured online-imagery review sheet before re-tuning heights (`p5 p6`), combining automated satellite extraction with traceable reference validation.',
    },
  ],
  stack: ['Python 3.11 / 3.12', 'GeoPandas', 'Rasterio', 'Sentinel-2', 'ICESat-2', 'InSAR', 'EGM2008', 'CityJSON', 'PMTiles', 'Ruff', 'pytest', 'GitHub Actions'],
  quickstartCommands: [
    'git clone https://github.com/AimenSayoud/AlGis.git && cd AlGis',
    'make env && conda activate alger3d',
    'make test    # hermetic synthetic suites, no credentials needed',
    'make check   # tests + ledger DAG + registry sync',
  ],
  screenshots: [
    {
      src: '/screenshots/alger3d-urban-form.svg',
      title: 'Verified Urban Form Metrics Across Algiers (reports/final_report.md)',
      caption: 'Measured footprint counts, median street-canyon gaps (4.07 m in Casbah vs 11.92 m in Bab El Oued), shared-wall ratios, and terrain drops across the 1.893 km² transect.',
    },
  ],
  labTitle: 'Algiers 1.893 km² Transect & Morphology Explorer',
  labSubtitle: 'Inspect how urban density, slope, and satellite height-model failure modes shift from sea level to hillside.',
};
