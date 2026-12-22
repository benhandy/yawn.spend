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
    "request", "server_error", "preview_rejected", "queue_delay", "held", "failed",
    "ready", "duplicate", "retry", "purge_failed", "purge_complete",
})
HOURS = 24


def audit(member, action):
    from .models import Audit
    Audit.objects.create(workspace_id=member.workspace_id, actor_id=member.user_id, action=action)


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
        with closing(sqlite3.connect(path, timeout=0.1)) as db, db:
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
        observe("request", (perf_counter() - start) * 1000)
        if response.status_code >= 500:
            observe("server_error")
        return response
    return timed


def summary(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute("""SELECT metric, sum(n), sum(elapsed), max(peak)
            FROM counters WHERE hour > ? GROUP BY metric""", (int(time() // 3600) - HOURS,))
        return {name: dict(count=n, mean_ms=round(total/n), max_ms=peak)
                for name, n, total, peak in rows if name in METRICS}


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
    cli.add_argument("action", nargs="?", default="status", choices=["status", "pause", "resume"])
    action = cli.parse_args().action
    if action != "status":
        set_pause(action == "pause")
    print("Imports paused" if paused() else "Imports enabled")
    try:
        print(json.dumps(summary(settings.OPS_PATH), indent=2))
    except sqlite3.Error:
        print("No readable counters. Check the local service.")
