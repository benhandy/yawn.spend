#!/usr/bin/env bash
# Only committed, fictional inputs. No dependency on the active service or its state.
set -euo pipefail
umask 077
source_dir=$(mktemp -d)
cleanup() {
  local state="$source_dir/private/enterprise"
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
python -m enterprise.rehearsal
