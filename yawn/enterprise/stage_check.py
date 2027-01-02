"""Fault injection restricted to the local synthetic stage."""
import json
import subprocess
import sys
import time
from urllib.error import HTTPError

from .runtime import event
from .stage import LOCAL, module


def unavailable(url):
    try:
        LOCAL.open(url, timeout=3).close()
    except HTTPError as exc:
        if exc.code == 503:
            return
    raise RuntimeError("Readiness did not close")


def migration_roundtrip(stack):
    """Only the new, never-served verification cluster is eligible."""
    if stack.env["YAWN_FRESH_CHECK"] != "1" or stack.children:
        raise RuntimeError("Fresh check required")
    stack.run([sys.executable, "-m", "enterprise", "migrate", "enterprise", "0015", "--noinput"],
              stdout=subprocess.DEVNULL)
    result = subprocess.run(module("runtime", "check"), env=stack.env, timeout=12, capture_output=True)
    if result.returncode != 1 or b"runtime_refused" not in result.stdout:
        raise RuntimeError("Service should refuse an older schema")
    stack.initialize()
    event("migration_roundtrip", old_schema_refused=True)


def lost_application(stack, snapshot):
    """Exercise both archives with the disposable app and its socket path gone."""
    if stack.env["YAWN_FRESH_CHECK"] != "1" or stack.children:
        raise RuntimeError("Stopped verification cluster required")
    env = {k: stack.env[k] for k in ("PATH", "YAWN_ARCHIVES", "YAWN_RECOVERY_KEYS",
                                     "YAWN_CHECKPOINTS", "YAWN_RECEIPTS_FILE")}
    targets = [stack.state / name for name in ("rotated", "new-key", "new-control")]
    for target in targets:
        target.mkdir(mode=0o700)
    business = stack.state / "business"
    unavailable = business.rename(stack.state / "unavailable")
    try:
        result = subprocess.run(module("cold_recovery", snapshot, "--rotate-to", *targets),
                                env=env, check=True, capture_output=True, text=True, timeout=180)
        evidence = json.loads(result.stdout)
        if not evidence["rotated"] or business.exists():
            raise RuntimeError("Rotation or application isolation failed")
        return evidence
    finally:
        unavailable.rename(business)


def verify(stack, *, demo=False):
    if not demo:
        duplicate = subprocess.run(module("runtime", "worker"), env=stack.env, timeout=12,
                                   capture_output=True, text=True)
        if duplicate.returncode != 1 or "RuntimeError" not in duplicate.stdout:
            raise RuntimeError("Expected duplicate worker refusal")
    for key, name in zip(("YAWN_ARCHIVES", "YAWN_RECOVERY_KEYS", "YAWN_CHECKPOINTS"),
                         ("vault", "vault-key", "comparison")):
        folder = stack.state / name
        folder.mkdir(mode=0o700, exist_ok=True)
        stack.env[key] = str(folder)
    actions = iter(["outage", "resume", "pause", "recover"] + ([] if demo else ["restart", "deleted"]))
    with subprocess.Popen(["node", "enterprise/stage_flow.cjs", "demo" if demo else "check"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=stack.env) as flow:
        try:
            for command in flow.stdout:
                step = command.strip()
                if step != next(actions, None):
                    raise RuntimeError("Unexpected stage action")
                then = time.monotonic()
                if step == "outage":
                    stack.stop("issuer")
                elif step == "resume":
                    stack.start("issuer")
                    stack.ready()
                elif step == "pause":
                    stack.stop("worker", abrupt=True)
                    unavailable(stack.app + "/health/ready/")
                else:
                    if step in ("restart", "deleted"):
                        for service in ("web", "worker"):
                            stack.stop(service)
                        if step == "restart":
                            snapshot = stack.run(module("recovery", "snapshot"), capture_output=True,
                                                 text=True).stdout.strip()
                        else:
                            stack.run(module("recovery", "checkpoint"))
                    if step == "recover":
                        # A queued upload is durable even when PostgreSQL itself
                        # stops while the web process is serving requests.
                        stack.database_stop()
                        unavailable(stack.app + "/health/ready/")
                        unavailable(stack.app + "/budget/")
                    stack.shutdown()
                    if step == "deleted":
                        evidence = lost_application(stack, snapshot)
                        if not evidence["deletion_replay"] or evidence["promoted"] or evidence["matched_periods"] != 3:
                            raise RuntimeError("Recovery did not enforce deletion")
                        event("offline_restore", **evidence)
                    stack.initialize()
                    for service in ("issuer", "worker", "web"):
                        stack.start(service)
                    stack.ready()
                event("stage_step", step=step, milliseconds=round((time.monotonic()-then)*1000))
                flow.stdin.write("ok\n")
                flow.stdin.flush()
            if flow.wait(timeout=10) or next(actions, None):
                raise RuntimeError("Browser rehearsal incomplete")
        finally:
            if flow.poll() is None:
                flow.kill()
    event("stage_passed", seeded=demo)
