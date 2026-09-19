#!/usr/bin/env bash
# Execute a phase notebook headlessly and archive the executed copy.
#
# The committed source of truth is the jupytext percent-format `.py`; the `.ipynb` is a
# build artefact, which is why notebooks/*.ipynb is git-ignored. This converts, executes
# with papermill, and leaves a timestamped executed notebook under reports/runs/ so a
# result can always be traced back to the run that produced it.
#
#   scripts/run_notebook.sh notebooks/05_heights_ensemble.py [-p key value ...]

set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "usage: $0 <notebook.py|notebook.ipynb> [papermill args...]" >&2
    exit 2
fi

src="$1"; shift
[[ -f "$src" ]] || { echo "error: $src not found" >&2; exit 1; }

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
stem="$(basename "${src%.*}")"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"

# Ensure alger3d environment bin is on PATH if installed
if [[ -d "$HOME/.micromamba/envs/alger3d/bin" ]]; then
    export PATH="$HOME/.micromamba/envs/alger3d/bin:$PATH"
fi

# Load credentials and configuration from .env if present
if [[ -f "$root/.env" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "$root/.env"
    set +a
fi

if [[ "$src" == *.py ]]; then
    ipynb="${src%.py}.ipynb"
    echo "-> jupytext --to notebook $src"
    jupytext --to notebook --output "$ipynb" "$src"
else
    ipynb="$src"
fi

mkdir -p "$root/reports/runs"
out="$root/reports/runs/${stem}_${stamp}.ipynb"

echo "-> papermill $ipynb"
papermill "$ipynb" "$out" --cwd "$(dirname "$ipynb")" "$@"
echo "-> executed notebook archived at reports/runs/${stem}_${stamp}.ipynb"
