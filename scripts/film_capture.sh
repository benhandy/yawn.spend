#!/usr/bin/env bash
# Run from the checkout root in the enterprise test environment.
# Capture committed UI only. The database, server and identities are disposable.
set -euo pipefail
umask 077
mkdir -p "${1:?Provide a directory outside the published site for the frames}"
export FILM_OUTPUT="$(cd "$1" && pwd -P)"
export FILM_MODE="${2:-capture}"
export NODE_PATH="$PWD/node_modules${NODE_PATH:+:$NODE_PATH}"
work="$(mktemp -d)"
worker=
cleanup() {
  local state="$work/private/enterprise"
  if [ -n "$worker" ]; then kill "$worker" 2>/dev/null || true; wait "$worker" || true; fi
  if [ -f "$state/db/postmaster.pid" ]; then pg_ctl -D "$state/db" -m fast -w stop || return 1; fi
  if [ -s "$state/socket" ]; then rmdir "$(cat "$state/socket")"; fi
  rm -r -- "$work"
}
trap cleanup EXIT
git archive HEAD | tar -xf - -C "$work"
cp scripts/film_capture.cjs scripts/enterprise_journey.cjs "$work/scripts/"
cd "$work"
export YAWN_DISPOSABLE="$(pwd -P)"
bash enterprise/local.sh setup
python -m enterprise worker &
worker=$!
DJANGO_SETTINGS_MODULE=enterprise.settings python - <<'PY'
import os
import subprocess
import threading

from django.core.wsgi import get_wsgi_application
from enterprise.cycles import CycleServer, QuietHandler

class RecordingHandler(QuietHandler):
    # Allow idle browser connections during a full film plus the reading pauses.
    # Normal tests and the workspace keep their original request timeout.
    timeout = 180


handler = RecordingHandler if os.environ.get("DEMO_RECORD") == "1" else QuietHandler
with CycleServer(("127.0.0.1", 0), handler) as server:
    server.set_app(get_wsgi_application())
    from enterprise import fixtures, retention
    retention.check()
    if fixtures.User.objects.exists():
        raise SystemExit("Film requires a fresh cluster")
    fixtures.provision()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        script = {"capture": "film_capture", "journey": "enterprise_journey"}[os.environ["FILM_MODE"]]
        subprocess.run(["node", f"scripts/{script}.cjs", str(server.server_port)], check=True)
    finally:
        server.shutdown()
    if server.failed:
        raise RuntimeError("Unexpected server error")
PY
