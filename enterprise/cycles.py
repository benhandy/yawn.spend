"""Run Chromium against a new disposable cluster on an OS-selected loopback port."""
import json
import os
import subprocess
import threading
import sys
from pathlib import Path

from django.core.wsgi import get_wsgi_application
from pilot.__main__ import LocalServer, QuietHandler


class CycleServer(LocalServer):
    failed = False

    def handle_error(self, request, client_address):
        error = sys.exc_info()[1]
        if isinstance(error, (BrokenPipeError, ConnectionResetError)):
            return  # Closing a browser context can interrupt a keep-alive socket.
        self.failed = True
        print(type(error).__name__, flush=True)


def main():
    root = Path(__file__).resolve().parent.parent
    if os.environ.get("YAWN_DISPOSABLE") != str(root) or (root / ".git").exists():
        raise SystemExit("Run bash enterprise/rehearse.sh cycles from the checkout.")
    os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
    with CycleServer(("127.0.0.1", 0), QuietHandler) as server:
        server.set_app(get_wsgi_application())
        from . import fixtures, retention
        retention.check()
        if fixtures.User.objects.exists():
            raise SystemExit("Expected a fresh cluster.")
        mode = sys.argv[1] if len(sys.argv) > 1 else "cycles"
        if mode not in ("cycles", "duplicates", "returning", "responsive"):
            raise SystemExit("Unknown panel")
        if mode == "returning":
            panel = [{"id": "summit", "name": "Summit Studio"}, {"id": "forest", "name": "Forest Design"}]
        else:
            folder = "cycles" if mode == "responsive" else mode
            panel = json.loads((root / f"evaluation/{folder}/panel.json").read_text())
            if folder == "cycles":
                # The scorer has already verified the archive. Remove the withheld
                # clean export before either journey can open it.
                (root / "evaluation/cycles/opal-2.csv").unlink()
        if mode == "duplicates":
            panel = [{"id": b["id"], "name": b["id"].title() + " Studio"} for b in panel["cases"]]
        fixtures.provision([(b["id"], b["name"]) for b in panel])
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            script = "cycles" if mode == "responsive" else mode
            subprocess.run(["node", f"enterprise/{script}.cjs", str(server.server_port), mode], check=True)
        finally:
            server.shutdown()
        if server.failed:
            raise RuntimeError("Unexpected local server error")


if __name__ == "__main__":
    main()
