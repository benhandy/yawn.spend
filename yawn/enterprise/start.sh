#!/usr/bin/env bash
# Start both previews from the checkout root. Leave the private DB intact.
set -eu
bash enterprise/local.sh setup
python -m enterprise worker &
worker=$!
python -m public.serve &
site=$!
python -m enterprise &
app=$!
trap 'kill "$worker" "$site" "$app" 2>/dev/null || true' EXIT
echo 'Open http://localhost:8770/ · Private workspace http://127.0.0.1:8771/'
while kill -0 "$worker" && kill -0 "$site" && kill -0 "$app"; do sleep 5; done
exit 1
