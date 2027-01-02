"""Process and dependency probes for the single-host rehearsal."""
from contextlib import contextmanager
import fcntl
import os
import sqlite3
import time

from django.conf import settings
from django.db import DatabaseError
from django.http import JsonResponse
from django.views.decorators.http import require_safe


@contextmanager
def worker_lease():
    if getattr(settings, "SHARED_REHEARSAL", False):
        from .shared import lease
        with lease() as heartbeat:
            yield heartbeat
        return
    # The OS releases the lock even on an abrupt exit. A live but blocked
    # process also loses readiness if it stops completing queue polls.
    with settings.WORKER_LEASE.open("ab") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.utime(lease.fileno(), (0, 0))
        yield lambda: os.utime(lease.fileno())


def worker_ready():
    if getattr(settings, "SHARED_REHEARSAL", False):
        from .shared import ready
        return ready()
    with settings.WORKER_LEASE.open("rb") as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0 <= time.time() - os.fstat(lease.fileno()).st_mtime < 30
        return False


@require_safe
def live(request):
    return JsonResponse({"status": "live"})


def ledger_available():
    from . import retention

    try:
        # The lineage comparison queries PostgreSQL and the separate ledger.
        # Never replay, confirm or repair a deletion during an HTTP request.
        with retention.ledger() as ledger:
            return ledger.execute("SELECT business FROM receipts WHERE confirmed=0 LIMIT 1").fetchone() is None
    except (DatabaseError, sqlite3.Error, RuntimeError, OSError, TypeError):
        return False


def require_ledger(get_response):
    def respond(request):
        if request.path_info not in ("/health/live/", "/health/ready/") and not ledger_available():
            return JsonResponse({"status": "unavailable"}, status=503)
        return get_response(request)
    return respond


@require_safe
def ready(request):
    try:
        if ledger_available() and worker_ready():
            return JsonResponse({"status": "ready"})
    except (DatabaseError, sqlite3.Error, RuntimeError, OSError, TypeError):
        pass
    return JsonResponse({"status": "unavailable"}, status=503)
