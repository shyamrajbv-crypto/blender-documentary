#!/usr/bin/env bash
# Create a working project: ./setup.sh PROJECT_DIR
# Copies the engine and starter scene, installs three.js and Python packages, bakes textures.
set -euo pipefail
SKILL="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="${1:?usage: setup.sh PROJECT_DIR}"
mkdir -p "$P" && cd "$P"
# never overwrite a scene that is already being worked on
put() { mkdir -p "$2"; for f in "$1"/*; do [ -e "$2/$(basename "$f")" ] || cp "$f" "$2/"; done; }
put "$SKILL/engine" engine; put "$SKILL/scripts" scripts; put "$SKILL/starter" .
[ -f package.json ] || npm init -y >/dev/null
[ -d node_modules/three ] || npm i three@0.188 meshoptimizer >/dev/null
python3 -c 'import numpy,scipy,PIL' 2>/dev/null || python3 -m pip install -q numpy scipy pillow
node -e "try{require('playwright')}catch{process.exit(1)}" 2>/dev/null || [ -d "$(npm root -g)/playwright" ] || { npm i playwright >/dev/null; npx playwright install chromium; }
[ -f textures/surface.png ] || python3 scripts/make_textures.py textures
command -v ffmpeg >/dev/null || echo "NOTE: ffmpeg is missing; install it before encoding"
echo "Ready. Next: node scripts/render.mjs test 'w=960&h=540&sub=2' 0,60"
