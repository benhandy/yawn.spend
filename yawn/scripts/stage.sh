#!/usr/bin/env bash
# Local-only synthetic rehearsal. Do not inherit hosted credentials or destinations.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
case "${1:-demo}" in
  demo|run|verify|identity|interop|publish|follow) action=${1:-demo} ;;
  *) echo "Use demo, run, verify, identity, interop, follow or publish." >&2; exit 2 ;;
esac
if [[ ${YAWN_ENV:-local} != local || ${YAWN_RUNTIME:-stage-test} != stage-test || -n ${YAWN_SITE_ORIGIN:-} || -n ${YAWN_APP_ORIGIN:-} || ${YAWN_SITE_PROFILE:-local} != local ]]; then
  echo "Only a local rehearsal is allowed." >&2; exit 2
fi
if [[ -x /opt/homebrew/opt/postgresql@14/bin/pg_config ]] && ! command -v pg_config >/dev/null; then
  export PATH="/opt/homebrew/opt/postgresql@14/bin:$PATH"
fi
export PATH="$(pg_config --bindir):$PATH"
for tool in python3.13 initdb pg_ctl pg_dump pg_restore psql createdb createuser; do
  command -v "$tool" >/dev/null || { echo "Install Python 3.13 and PostgreSQL client and server tools." >&2; exit 1; }
done
# The macOS parser cannot and must not read private/.
prefix="$PWD/.stage-tools"
mkdir -p "$prefix"
if [[ ! -f "$prefix/venv/bin/python" ]];then python3.13 -m venv "$prefix/venv";fi
export PATH="$prefix/venv/bin:$PATH"
stamp=$(python -c 'import hashlib,sys;print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())' < <(cat enterprise/requirements-3.13.lock enterprise/requirements.txt enterprise/runtime.lock))
if [[ ! -f "$prefix/installed" || $(cat "$prefix/installed") != "$stamp" ]]; then
  python -m pip install --disable-pip-version-check --only-binary=:all: --require-hashes \
    -r enterprise/requirements-3.13.lock -r enterprise/requirements.txt -r enterprise/runtime.lock
  python -m pip check
  echo "$stamp" > "$prefix/installed"
fi
if [[ $action = publish || $action = follow ]]; then exec python -m enterprise.stage "$@"; fi
if [[ $action = verify || $action = identity || $action = interop || ( $action = demo && ! -d private/stage/business ) ]]; then
  export NODE_PATH="$prefix/node_modules"
  if [[ ! -f "$prefix/browser-1.62.1" ]]; then
    npm install --prefix "$prefix" --no-audit --no-fund --ignore-scripts --no-save --package-lock=false playwright@1.62.1 axe-core@4.14.1
    "$prefix/node_modules/.bin/playwright" install --only-shell chromium
    touch "$prefix/browser-1.62.1"
  fi
fi
if [[ $action = interop ]]; then
  npm ci --prefix evaluation/identity --ignore-scripts --no-audit --no-fund
fi
if [[ $action = verify || $action = identity || $action = interop ]]; then
  exec python -m enterprise.stage "$action"
fi
export YAWN_WEB_PORT=8771
python -m enterprise.stage_site &
site=$!
trap 'kill "$site" 2>/dev/null || true' EXIT
echo 'Local preview at http://127.0.0.1:8770/ · fictional data only'
python -m enterprise.stage "$action"
