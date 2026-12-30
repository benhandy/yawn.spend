"""Synthetic loopback stack. Never starts a hosted service."""
import argparse
import fcntl
import os
from pathlib import Path
import secrets
import shutil
import signal
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from cryptography.fernet import Fernet

from .runtime import event

ROOT = Path(__file__).resolve().parent.parent
LOCAL = build_opener(ProxyHandler({}))


def private(path):
    path.mkdir(mode=0o700, exist_ok=True)
    if path.is_symlink() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise RuntimeError("Private directory required")


def environment(state):
    control = state / "control"
    return {k: v for k, v in os.environ.items() if not k.startswith(("YAWN_", "PG", "DJANGO_"))} | dict(
        YAWN_RUNTIME="stage-test", YAWN_ENV="local", YAWN_FRESH_CHECK=str(int(state.name == "stage-check")),
        YAWN_WEB_PORT=os.getenv("YAWN_WEB_PORT", "58812"), YAWN_ISSUER_PORT=os.getenv("YAWN_ISSUER_PORT", "58813"),
        YAWN_ISSUER_DIR=str(control / "issuer"), YAWN_SECRET_KEY_FILE=str(control / "signing"),
        YAWN_IMPORT_KEY_FILE=str(control / "imports"), YAWN_RECEIPTS_FILE=str(control / "ledger.sqlite3"),
        YAWN_FREE_ACCOUNTS="10", YAWN_FREE_WORKSPACES="3", YAWN_FREE_REVIEWERS="3",
        YAWN_FREE_IMPORTS="50", YAWN_FREE_MB_PER_MINUTE="5", YAWN_ENROLLMENT="open",
    )


def module(name, *args):
    return [sys.executable, "-m", "enterprise." + name, *args]


class Stack:
    def __init__(self, state):
        self.state = state
        self.env = environment(state)
        self.db = state / "business/db"
        self.children = {}
        self.app = "http://127.0.0.1:" + str(int(self.env["YAWN_WEB_PORT"]))
        self.provider = "http://localhost:" + str(int(self.env["YAWN_ISSUER_PORT"]))

    def run(self, args, **kwargs):
        return subprocess.run(args, env=self.env, check=True, **kwargs)

    def initialize(self):
        control = self.state / "control"
        ledger = Path(self.env["YAWN_RECEIPTS_FILE"])
        new = not (self.state / "business").exists() and not control.exists()
        if new:
            private(control)
            (control / "signing").write_text(secrets.token_urlsafe(64))
            (control / "imports").write_bytes(Fernet.generate_key())
            self.run(module("issuer", "prepare"))
            (control / "origin").write_text(self.provider)
        else:
            private(control)
            if (control / "origin").read_text() != self.provider:
                raise RuntimeError("Restore the original issuer port to access this rehearsal")
            for path in (self.db / "PG_VERSION", control / "signing", control / "imports",
                         control / "issuer/private.pem", control / "issuer/public.pem", ledger):
                if not path.is_file() or path.is_symlink() or path.stat().st_mode & 0o077:
                    raise RuntimeError("Incomplete rehearsal state")
        env = self.env.copy()
        if new:
            del env["YAWN_RECEIPTS_FILE"]
        subprocess.run(["bash", "enterprise/local.sh", "setup"], env=env, check=True, stdout=subprocess.DEVNULL)
        if new:
            (self.state / "business/deletions.sqlite3").rename(ledger)
        self.run(module("runtime", "check"))

    def start(self, service):
        args = module("issuer", "serve") if service == "issuer" else module("runtime", service)
        if service in self.children:
            raise RuntimeError("Already running")
        self.children[service] = subprocess.Popen(args, env=self.env)

    def stop(self, service, *, abrupt=False):
        process = self.children.pop(service)
        process.kill() if abrupt else process.terminate()
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    def database_stop(self):
        if (self.db / "postmaster.pid").exists():
            self.run(["pg_ctl", "-D", str(self.db), "-m", "fast", "-w", "stop"], stdout=subprocess.DEVNULL)

    def shutdown(self):
        for name in list(self.children)[::-1]:
            self.stop(name)
        self.database_stop()

    def supervise(self):
        for name, child in self.children.items():
            if child.poll() is not None:
                event("service_stopped", service=name)
                raise RuntimeError("Child exited")

    def ready(self):
        for url in (self.provider + "/health/", self.app + "/health/ready/"):
            for _ in range(100):
                self.supervise()
                try:
                    with LOCAL.open(url, timeout=1) as result:
                        if result.status == 200:
                            break
                except (URLError, OSError):
                    pass
                time.sleep(.2)
            else:
                raise RuntimeError("Readiness failed")
        self.supervise()
        event("synthetic_only", registration=self.app + "/signup/", sign_in=self.app + "/login/")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("run", "publish", "follow", "verify", "demo", "identity", "interop"), nargs="?", default="run")
    cli.add_argument("args", nargs="*")
    opts = cli.parse_args()
    if os.getenv("YAWN_ENV", "local") != "local" or os.getenv("YAWN_RUNTIME", "stage-test") != "stage-test":
        cli.error("Use an explicit local environment")
    os.chdir(ROOT)
    os.umask(0o077)
    os.environ["PATH"] = str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"]
    identity = opts.action in ("identity", "interop")
    check = opts.action == "verify" or identity
    state = ROOT / "private" / ("stage-check" if check else "stage")
    stack = Stack(state)
    if identity:
        stack.env.update(YAWN_FACTOR_CHECK="required", YAWN_NODE_PROVIDER=str(int(opts.action == "interop")))
        for key in ("DEBUG", "NODE_DEBUG", "NODE_OPTIONS"):
            stack.env.pop(key, None)
    if opts.action == "follow":
        return subprocess.call(module("inbox_publish", "--follow", *opts.args), env=stack.env)
    if opts.action == "publish":
        return subprocess.call(module("inbox_publish", *opts.args), env=stack.env)
    if opts.args:
        cli.error("Unexpected arguments")
    (ROOT / "private").mkdir(exist_ok=True)
    private(state)
    with (state / "supervisor").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (stack.db / "postmaster.pid").exists():
            cli.error("Existing PostgreSQL process or stale PID. Inspect before restarting.")
        if check and len(list(state.iterdir())) != 1:
            cli.error("Check state exists. Inspect and move private/stage-check before retrying.")
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        try:
            fresh = not stack.db.exists()
            stack.initialize()
            if opts.action == "verify":
                from .stage_check import migration_roundtrip
                migration_roundtrip(stack)
            for name in ("issuer", "worker", "web"):
                stack.start(name)
            stack.ready()
            if identity:
                from evaluation.month_end.fixtures import generate
                generate(state / "bills")
                stack.run(["node", "enterprise/identity_flow.cjs"], timeout=120)
                event("identity_passed", provider=opts.action)
            elif opts.action == "verify":
                from .stage_check import verify
                verify(stack)
            else:
                if opts.action == "demo" and fresh:
                    from .stage_check import verify
                    verify(stack, demo=True)
                while True:
                    time.sleep(1)
                    stack.supervise()
        finally:
            stack.shutdown()
        if check:
            shutil.rmtree(state)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        event("stopped")
