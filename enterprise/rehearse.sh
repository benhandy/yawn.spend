#!/usr/bin/env bash
# Only committed, fictional inputs. No dependency on the active service or its state.
set -euo pipefail
umask 077
worker=
export NODE_PATH="$PWD/node_modules${NODE_PATH:+:$NODE_PATH}"
source_dir=$(mktemp -d)
cleanup() {
  local state="$source_dir/private/enterprise"
  if [ -n "${worker:-}" ]; then kill "$worker" 2>/dev/null || true; wait "$worker" || true; fi
  if [ -f "$state/db/postmaster.pid" ]; then
    pg_ctl -D "$state/db" -m fast -w stop || return 1
  fi
  if [ -s "$state/socket" ]; then
    rmdir "$(cat "$state/socket")" || true
  fi
  rm -r -- "$source_dir"
}
trap cleanup EXIT
git archive HEAD | tar -xf - -C "$source_dir"
cd "$source_dir"
export YAWN_DISPOSABLE="$(pwd -P)"
bash enterprise/local.sh setup
if [ "${1:-}" = preflight ] || [ "${1:-}" = owner ] || [ "${1:-}" = responsive ] || [ "${1:-}" = cycles ] || [ "${1:-}" = duplicates ] || [ "${1:-}" = returning ]; then
  if [ "$1" = returning ]; then
    python -m unittest evaluation.groups.test_controls evaluation.returning.test_controls
  elif [ "$1" = preflight ] || [ "$1" = owner ] || [ "$1" = responsive ]; then
    python -m unittest evaluation.cycles.test_answers
  else
    python -m unittest "evaluation.$1.test_answers"
  fi
  if [ "$1" = preflight ] || [ "$1" = owner ] || [ "$1" = cycles ] || [ "$1" = responsive ]; then
    # Only in the verified temporary archive. Withhold the clean file from every condition.
    rm -- "$source_dir/evaluation/cycles/opal-2.csv"
  fi
  if [ "$1" = preflight ] || [ "$1" = owner ]; then
    rm -- "$source_dir/evaluation/cycles/"{lake,reed}-2.csv
  fi
  python -m enterprise worker &
  worker=$!
  python -m enterprise.cycles "$1"
else
  python -m enterprise.rehearsal
fi
