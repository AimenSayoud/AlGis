#!/usr/bin/env bash
# Extract a DTM from the CARS DSM with Bulldozer (tier T2, ADR-0004).
#
# The parameter that matters is the maximum object size: too small and Casbah blocks
# survive into the "terrain", collapsing every height above them towards zero; too large
# and genuine terrain breaks on the slopes get smoothed away. Tune it, and record the
# value used in docs/phase_log.md.
#
#   scripts/bulldozer_run.sh [config/cars/bulldozer_<run>.yaml]

set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
config="${1:-$root/config/cars/bulldozer_default.yaml}"
image="${BULLDOZER_IMAGE:-cnes/bulldozer:latest}"

[[ -f "$config" ]] || { echo "error: Bulldozer config not found: $config" >&2; exit 1; }
[[ -f "$root/data/01_interim/vhr_dsm_0p5m.tif" ]] || {
    echo "error: run scripts/cars_run.sh first — no DSM at data/01_interim/vhr_dsm_0p5m.tif" >&2
    exit 1
}

echo "-> Bulldozer ($image) with $(basename "$config")"
docker run --rm \
    -v "$root/data/01_interim:/data" \
    -v "$(dirname "$config"):/data/config:ro" \
    "$image" \
    --conf /data/config/"$(basename "$config")"

echo "-> DTM written to data/01_interim/vhr_dtm_0p5m.tif"
echo "   Check that large Casbah blocks are removed and terrain breaks are kept."
