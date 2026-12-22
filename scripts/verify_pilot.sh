#!/usr/bin/env bash
# Run against a disposable committed tree. No live server or developer state needed.
set -euo pipefail
git rev-parse --verify HEAD
export NODE_PATH="${NODE_PATH:-$PWD/node_modules}"
export PYTHON="${PYTHON:-$(command -v python3)}"
work="$(mktemp -d)"
trap 'rm -r -- "$work"' EXIT
export YAWN_PILOT_DIR="$work/state"
mkdir -m 700 "$YAWN_PILOT_DIR"
mkdir "$work/source"
git archive HEAD | tar -xf - -C "$work/source"
if [[ -n "${SHOTS:-}" ]]; then
  mkdir -p "$SHOTS"
  SHOTS="$(cd "$SHOTS" && pwd)"
  export SHOTS
fi
cd "$work/source"
"$PYTHON" -m django makemigrations --check --dry-run --settings=pilot.settings
"$PYTHON" -m django test pilot --settings=pilot.settings --verbosity=2
node pilot/browser.cjs
