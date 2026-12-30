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
unset YAWN_RECEIPTS_FILE
export YAWN_DISPOSABLE="$(pwd -P)"
bash enterprise/local.sh setup
case "${1:-}" in
  close) python -m enterprise.close_recovery; exit ;;
  shared) python -m enterprise.shared_rehearsal; exit ;;
  returning)
    python -m unittest evaluation.groups.test_controls evaluation.returning.test_controls ;;
  duplicates)
    python -m unittest evaluation.duplicates.test_answers ;;
  cycles|responsive|owner|preflight)
    python -m unittest evaluation.cycles.test_answers
    # Withhold the reference files only in the verified disposable archive.
    rm -- "$source_dir/evaluation/cycles/opal-2.csv"
    if [ "$1" = preflight ] || [ "$1" = owner ]; then
      rm -- "$source_dir/evaluation/cycles/"{lake,reed}-2.csv
    fi ;;
  "") python -m enterprise.rehearsal; exit ;;
  *) echo "Unknown rehearsal" >&2; exit 2 ;;
esac
python -m enterprise worker &
worker=$!
python -m enterprise.cycles "$1"
