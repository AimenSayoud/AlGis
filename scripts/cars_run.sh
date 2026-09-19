#!/usr/bin/env bash
# Run CARS stereo reconstruction on a Linux worker (tier T2, ADR-0004).
#
# Licence obligation: raw VHR imagery stays inside data/00_raw/vhr/. This script mounts
# that directory read-only, so a misconfigured CARS run cannot write a derivative back
# into it or copy it elsewhere.
#
#   scripts/cars_run.sh [config/cars/cars_<acquisition>.json]

set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
config="${1:-$root/config/cars/cars_default.json}"
image="${CARS_IMAGE:-cnes/cars:latest}"

[[ -f "$config" ]] || { echo "error: CARS config not found: $config" >&2; exit 1; }
[[ -d "$root/data/00_raw/vhr" ]] || { echo "error: no VHR directory; phase P10 needs gate G4" >&2; exit 1; }

mkdir -p "$root/data/01_interim"

echo "-> CARS ($image) with $(basename "$config")"
docker run --rm \
    -v "$root/data/00_raw/vhr:/data/raw:ro" \
    -v "$root/data/01_interim:/data/out" \
    -v "$(dirname "$config"):/data/config:ro" \
    "$image" \
    /data/config/"$(basename "$config")"

echo "-> DSM written to data/01_interim/"
