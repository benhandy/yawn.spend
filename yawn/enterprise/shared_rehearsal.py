"""Start two loopback web processes and a separate worker in a fresh test cluster."""
from contextlib import ExitStack
from http.client import HTTPConnection
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from cryptography.fernet import Fernet


def wait_ready(port, web, expected):
    deadline = monotonic() + 15
    while monotonic() < deadline:
        if web.poll() is not None:
            raise RuntimeError("Web process stopped")
        client = HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            client.request("GET", "/health/ready/")
            if client.getresponse().status == expected:
                return
        except ConnectionRefusedError:
            pass
        finally:
            client.close()
        sleep(.1)
    raise RuntimeError("Worker readiness did not converge")


def main():
    if os.environ.get("YAWN_DISPOSABLE") != str(Path.cwd()) or Path(".git").exists() or Path("../.git").exists():
        raise RuntimeError("Use bash enterprise/rehearse.sh shared")
    with TemporaryDirectory() as root, ExitStack() as stack:
        env = dict(os.environ, YAWN_RUNTIME="shared-test", YAWN_ENROLLMENT="open", YAWN_FREE_ACCOUNTS="1",
                   YAWN_FREE_WORKSPACES="2", YAWN_FREE_REVIEWERS="2",
                   YAWN_FREE_IMPORTS="50", YAWN_FREE_MB_PER_MINUTE="5")
        for key, value in [("YAWN_SECRET_KEY_FILE", secrets.token_urlsafe(64)),
                           ("YAWN_IMPORT_KEY_FILE", Fernet.generate_key().decode())]:
            path = Path(root) / key
            path.touch(mode=0o600)
            path.write_text(value)
            env[key] = str(path)
        receipts = Path(root) / "receipts.sqlite3"
        Path("private/enterprise/deletions.sqlite3").rename(receipts)
        env["YAWN_RECEIPTS_FILE"] = str(receipts)
        command = [sys.executable, "-m", "enterprise.runtime"]

        for field in ("YAWN_SECRET_KEY_FILE", "YAWN_IMPORT_KEY_FILE", "YAWN_ENROLLMENT",
                      "YAWN_FREE_MB_PER_MINUTE", "YAWN_RECEIPTS_FILE"):
            incomplete = dict(env)
            del incomplete[field]
            result = subprocess.run([*command, "check"], env=incomplete, timeout=10, capture_output=True)
            if result.returncode != 1 or b"runtime_refused" not in result.stdout:
                raise RuntimeError("Incomplete shared settings were not refused")

        def spawn(action, port):
            child = subprocess.Popen([*command, action], env=dict(env, YAWN_WEB_PORT=str(port)))
            stack.callback(child.wait, timeout=5)
            stack.callback(child.terminate)
            return child

        servers = {}
        for _ in range(2):
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            web = servers[port] = spawn("web", port)
            wait_ready(port, web, 503)
        worker = spawn("worker", port)
        for port, web in servers.items():
            wait_ready(port, web, 200)
        subprocess.run(["node", "enterprise/shared.cjs", *map(str, servers)], check=True, timeout=90)
        offline = receipts.with_suffix(".offline")
        receipts.rename(offline)
        for port, web in servers.items():
            wait_ready(port, web, 503)
            client = HTTPConnection("127.0.0.1", port, timeout=2)
            client.request("GET", "/signup/")
            assert client.getresponse().status == 503
            client.close()
        assert not receipts.exists()
        offline.rename(receipts)
        for port, web in servers.items():
            wait_ready(port, web, 200)
        worker.terminate()
        worker.wait(timeout=5)
        for port, web in servers.items():
            wait_ready(port, web, 503)
        if Path("private/enterprise/import.key").exists():
            raise RuntimeError("Unexpected local import key")
        print("Shared readiness, outage and key isolation passed")


if __name__ == "__main__":
    main()
