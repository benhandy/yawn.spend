"""Run Chromium against a new disposable cluster on an OS-selected loopback port."""
import json
import os
import subprocess
import threading
from pathlib import Path

from django.core.wsgi import get_wsgi_application
from pilot.__main__ import LocalServer, QuietHandler


def main():
    root = Path(__file__).resolve().parent.parent
    if os.environ.get("YAWN_DISPOSABLE") != str(root) or (root / ".git").exists():
        raise SystemExit("Run bash enterprise/rehearse.sh cycles from the checkout.")
    os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
    with LocalServer(("127.0.0.1", 0), QuietHandler) as server:
        server.set_app(get_wsgi_application())
        from . import fixtures, retention
        retention.check()
        if fixtures.User.objects.exists():
            raise SystemExit("Expected a fresh cluster.")
        panel = json.loads((root / "evaluation/cycles/panel.json").read_text())
        fixtures.provision([(b["id"], b["name"]) for b in panel])
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            subprocess.run(["node", "enterprise/cycles.cjs", str(server.server_port)], check=True)
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
