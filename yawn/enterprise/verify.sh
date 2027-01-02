#!/usr/bin/env bash
# Run in a clean disposable checkout, using the pinned release dependencies.
set -euo pipefail
python -m unittest discover -s evaluation
python -m evaluation.intake110.score main
python -m evaluation.intake110.score holdout
python -m evaluation.intake110.browser
python -m evaluation.score_blind discovery
python -m evaluation.score_blind holdout
python -m evaluation.score_blind discovery --study provider_study
python -m evaluation.score_blind holdout --study provider_study
python -m unittest public.test_build public.test_pairs public.test_demand public.test_pace public.test_portable
python -m public.portable
node public/interactive.cjs
python -m public.rehearse
bash enterprise/local.sh setup
bash enterprise/runtime-smoke.sh
python -m enterprise makemigrations --check --dry-run
python -m enterprise test enterprise enterprise.capacity evaluation.intake110.recovery
python -m enterprise worker &
worker=$!
python -m public.serve &
site=$!
trap 'kill "$worker" "$site" 2>/dev/null || true' EXIT
curl -fsS --retry 8 --retry-connrefused --retry-delay 1 http://localhost:8770/ >/dev/null
kill -0 "$site"
shasum -a 256 -c public/hero.sha256
node public/check.cjs
node public/film-check.cjs
OWN_WORKSPACE_SERVER=1 node enterprise/journey.cjs
journey_output=$(mktemp -d)
bash scripts/film_capture.sh "$journey_output" journey
rmdir "$journey_output"
