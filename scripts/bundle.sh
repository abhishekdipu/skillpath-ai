#!/usr/bin/env bash
# Build the submission bundle from the committed tree (no .venv, node_modules, runtime/, build outputs).
#   make bundle  ->  dist/skillpath-ai-submission.zip   (must be <= 8 MB)
set -euo pipefail
cd "$(dirname "$0")/.."
[ -z "$(git status --porcelain)" ] || { echo "commit your changes first (bundle is built from HEAD)"; exit 1; }
mkdir -p dist
out="dist/skillpath-ai-submission.zip"
git archive --format=zip --prefix=skillpath-ai/ -o "$out" HEAD
bytes=$(wc -c < "$out" | tr -d ' ')
mb=$(python3 -c "print(f'{$bytes/1e6:.2f}')")
echo "$out  ${mb} MB  ($(unzip -l "$out" | tail -1 | awk '{print $2}') files, commit $(git rev-parse --short HEAD))"
python3 -c "import sys; sys.exit(0 if $bytes <= 8_000_000 else 1)" || { echo "✗ over the 8 MB limit"; exit 1; }
echo "✓ within the 8 MB limit"
