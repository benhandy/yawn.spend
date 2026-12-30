"""Operator-only snapshot. Never add this installation-wide information to a team route."""
from datetime import date, datetime, timezone
from http.client import HTTPConnection, HTTPException
import json
from time import monotonic

from django.conf import settings
from django.db import connection

from . import diagnostics, readiness, recovery

# PostgreSQL support calendar, reviewed 2026-12. Check exact patch status separately.
# https://www.postgresql.org/support/versioning/
LAST_RELEASE = {
    14: date(2026, 11, 12), 15: date(2027, 11, 11), 16: date(2028, 11, 9),
    17: date(2029, 11, 8), 18: date(2030, 11, 14), 19: date(2031, 11, 19),
}
STOP = {
    "database": "Keep traffic offline and restore the private database connection first.",
    "runtime_role": "Reapply the reviewed runtime grants before admitting traffic.",
    "row_policies": "Check forced row policies and the runtime role against this release.",
    "migrations": "Match the release and database migration history before starting services.",
    "deletion_ledger": "Reconcile the independent deletion ledger and database lineage offline.",
    "identity": "Restore the configured test issuer and verify its discovery settings.",
    "worker": "Restart one import worker and confirm that its heartbeat advances.",
    "web_live": "Inspect the loopback web process and its configured port.",
    "web_ready": "Keep traffic offline until the service reports ready.",
}
REVIEW = {
    "imports_enabled": "Check why imports were paused before resuming intake.",
    "support_ended": "Plan a supported PostgreSQL upgrade and prove the restore before deployment.",
    "support_unverified": "Verify PostgreSQL support and patch status against the vendor calendar.",
    "check_storage_before_import": "Pause intake until free space and backup capacity are confirmed.",
    "check_snapshot_and_checkpoint": "Stop writers and verify a fresh archive with its independent checkpoint.",
    "inspect_import_backlog": "Review unfinished imports over 60 seconds old before retrying.",
    "queue_probe_unavailable": "Check import queue visibility before accepting more work.",
    "counters_unavailable": "Restore access to the local counters and sample again.",
    "no_recent_samples": "Check for traffic and working counters in the last two UTC buckets.",
    "failed": "Investigate recent import failures before resubmission.",
    "purge_failed": "Reconcile failed deletions against the ledger before any recovery.",
    "server_error": "Investigate recent server errors using restricted local records.",
    "health_refusal": "Check recent readiness failures against the service restart history.",
    "slow_import": "Review import capacity and worker progress against the 15 second target.",
}


def probe(port, name):
    """Single loopback endpoint, no proxies, credentials or redirect handling."""
    client = HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        client.request("GET", f"/health/{name}/")
        response = client.getresponse()
        return bool(response.status == 200 and json.loads(response.read(128)) == {"status": name})
    except (ValueError, OSError, HTTPException):
        return False
    finally:
        client.close()


def database(today):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('server_version_num')::integer / 10000, "
                           "pg_database_size(current_database())")
            major, size = cursor.fetchone()
        status = "unverified"
        if major in LAST_RELEASE:
            status = "ended" if today > LAST_RELEASE[major] else "listed"
        elif major < min(LAST_RELEASE):
            status = "ended"
        return dict(major=major, size_mib=(size + 2**20 - 1) // 2**20, support=status)
    except Exception:
        return dict(major=None, size_mib=None, support="unverified")


def actions(checks, identity, db, signals):
    """Prioritize root causes and never interpolate exception text or untrusted labels."""
    stops, reviews = [], []
    if not checks["database"]:
        stops.append("database")
    else:
        stops.extend(k for k in ("runtime_role", "row_policies", "migrations", "deletion_ledger")
                     if not checks[k])
        if db["support"] != "listed":
            reviews.append("support_" + db["support"])
    if identity == "fixture_unavailable":
        stops.append("identity")
    if not checks["worker"]:
        stops.append("worker")
    if not checks["web_live"]:
        stops.append("web_live")
    elif not checks["web_ready"] and not stops:
        stops.append("web_ready")
    if not checks["imports_enabled"]:
        reviews.append("imports_enabled")
    reviews.extend(key for key in signals if key in REVIEW)
    return ([dict(code=key, severity="stop", instruction=STOP[key]) for key in stops] +
            [dict(code=key, severity="review", instruction=REVIEW[key]) for key in reviews])


def collect(port):
    start = monotonic()
    now = datetime.now(timezone.utc)
    checks = readiness.diagnose()
    db = database(now.date())
    checks.update(database=db["major"] is not None, web_live=probe(port, "live"),
                  web_ready=probe(port, "ready"))
    identity = "local_accounts"
    if getattr(settings, "MANAGED_IDENTITY", False):
        from . import managed
        identity = "fixture_reachable" if managed.available() else "fixture_unavailable"
    details = diagnostics.report(checks)
    steps = actions(checks, identity, db, details["signals"])
    return dict(captured_utc=now.isoformat(timespec="seconds"), checks=checks, operations=details,
                database=db, identity=identity, probe_ms=round((monotonic()-start) * 1000),
                recovery=dict(status="unverified", age_limit_seconds=recovery.MAX_AGE),
                actions=steps, verdict=steps[0]["severity"] if steps else "clear")
