"""Operator-only snapshot. Never add this installation-wide information to a team route."""
from datetime import date, datetime, timezone
from http.client import HTTPConnection, HTTPException
import json
from time import monotonic

from django.conf import settings
from django.db import connection

from . import diagnostics, readiness, recovery
from .operator_actions import actions

# PostgreSQL support calendar, reviewed 2026-12. Check exact patch status separately.
# https://www.postgresql.org/support/versioning/
LAST_RELEASE = {
    14: date(2026, 11, 12), 15: date(2027, 11, 11), 16: date(2028, 11, 9),
    17: date(2029, 11, 8), 18: date(2030, 11, 14), 19: date(2031, 11, 19),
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
