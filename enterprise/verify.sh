#!/usr/bin/env bash
# Run in a clean disposable checkout, using the pinned release dependencies.
set -euo pipefail
python -m unittest discover -s evaluation
bash enterprise/local.sh setup
python -m enterprise makemigrations --check --dry-run
python -m enterprise test enterprise
python -m public.serve &
site=$!
python -m enterprise &
app=$!
trap 'kill "$site" "$app" 2>/dev/null || true' EXIT
for url in http://localhost:8770/ http://127.0.0.1:8771/login/; do
  curl -fsS --retry 8 --retry-connrefused --retry-delay 1 "$url" >/dev/null
done
kill -0 "$site"
kill -0 "$app"
node public/check.cjs
node enterprise/journey.cjs
