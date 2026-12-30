"""Operator-only aggregate counters. No URL, identity, file or error arguments."""
import argparse
from contextlib import closing
import json
import os
import sqlite3
import sys
from time import perf_counter, time

from django.conf import settings
from django.db import transaction
from django.utils import timezone

METRICS = frozenset({
    "request", "server_error", "health_refusal", "preview_rejected", "queue_delay", "held", "failed",
    "ready", "duplicate", "retry", "purge_failed", "purge_complete", "access_denied",
})
HOURS = 24


def audit(member, action, *, subject=None):
    from .models import Audit
    Audit.objects.create(workspace_id=member.workspace_id, actor_id=member.user_id,
                         actor_seat=member.pk, subject_seat=subject, action=action)


def observe(metric, milliseconds=0):
    """Keep at most 24 hourly buckets. Telemetry failure cannot undo billing work."""
    if metric not in METRICS:
        raise ValueError("Unknown counter")
    path = settings.OPS_PATH
    if path is None:
        return
    hour = int(time() // 3600)
    ms = max(0, round(milliseconds))
    try:
        # SQLite busy handler absorbs short overlapping writes. Persistent contention
        # still drops only the counter, with no unbounded retry on the request path.
        with closing(sqlite3.connect(path, timeout=0.25)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS counters(
                hour INTEGER, metric TEXT, n INTEGER, elapsed INTEGER, peak INTEGER,
                PRIMARY KEY(hour, metric))""")
            db.execute("DELETE FROM counters WHERE hour <= ?", (hour - HOURS,))
            db.execute("""INSERT INTO counters VALUES (?, ?, 1, ?, ?)
                ON CONFLICT(hour, metric) DO UPDATE SET
                n=n+1, elapsed=elapsed+excluded.elapsed, peak=max(peak, excluded.peak)""",
                       (hour, metric, ms, ms))
    except sqlite3.Error:
        print("Local operational counters unavailable.", file=sys.stderr)


def record_job(job, metric):
    ms = (timezone.now() - job.created).total_seconds() * 1000
    transaction.on_commit(lambda: observe(metric, ms))


def measure(get_response):
    def timed(request):
        start = perf_counter()
        response = get_response(request)
        # A stopped worker deliberately makes readiness return 503. Keep probe
        # failures visible without measuring the observer as customer traffic.
        if request.path_info in ("/health/ready/", "/health/live/"):
            if response.status_code >= 500:
                observe("health_refusal")
            return response
        observe("request", (perf_counter() - start) * 1000)
        if response.status_code == 403:
            observe("access_denied")
        if response.status_code >= 500:
            observe("server_error")
        return response
    return timed


def summary(path, hours=HOURS):
    hour = int(time() // 3600)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute("""SELECT metric, sum(n), sum(elapsed), max(peak)
            FROM counters WHERE hour > ? AND hour <= ? GROUP BY metric""", (hour - hours, hour))
        return {name: dict(count=n, mean_ms=round(total/n), max_ms=peak)
                for name, n, total, peak in rows if name in METRICS}


def alerts(path):
    """Read the current and prior UTC buckets. Emit bounded local signals only."""
    try:
        metrics = summary(path, hours=2)
    except (sqlite3.Error, OSError):
        return ["counters_unavailable"]
    if not metrics:
        return ["no_recent_samples"]
    signals = [name for name in ("purge_failed", "server_error", "health_refusal", "failed") if name in metrics]
    if any(metrics.get(name, {}).get("max_ms", 0) > 15000
           for name in ("queue_delay", "ready", "held")):
        signals.append("slow_import")
    return signals


def paused():
    return (settings.STATE / "imports.paused").exists()


def set_pause(enabled):
    """Local operator control, never exposed as an HTTP action."""
    flag = settings.STATE / "imports.paused"
    if enabled:
        flag.touch(mode=0o600)
    else:
        flag.unlink(missing_ok=True)


if __name__ == "__main__":
    os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", nargs="?", default="status", choices=["status", "pause", "resume", "alerts"])
    action = cli.parse_args().action
    if action == "alerts":
        signals = alerts(settings.OPS_PATH)
        print(json.dumps({"signals": signals, "imports_paused": paused()}))
        sys.exit(1 if signals else 0)
    if action != "status":
        set_pause(action == "pause")
    print("Imports paused" if paused() else "Imports enabled")
    try:
        print(json.dumps(summary(settings.OPS_PATH), indent=2))
    except sqlite3.Error:
        print("No readable counters. Check the local service.")
