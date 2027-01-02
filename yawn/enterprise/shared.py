"""Multi-process loopback rehearsal. All processes use the same PostgreSQL database."""
import os
from contextlib import contextmanager

from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured
from django.db import connection, transaction
import psycopg

from .hosted import _secret

# Database-local, independent advisory lock lanes. No customer identifiers.
_NAMESPACE = 731041
_WORKER, _REGISTRATION, _IDENTITY, _PREVIEW = range(1, 5)


def configure(settings):
    from .limits import limit

    key = _secret(os.environ, "YAWN_SECRET_KEY_FILE")
    queue = _secret(os.environ, "YAWN_IMPORT_KEY_FILE")
    if len(key) < 50 or queue == key:
        raise ImproperlyConfigured("Separate signing and import keys are required")
    for name in ("WORKSPACES", "REVIEWERS", "IMPORTS", "ACCOUNTS", "MB_PER_MINUTE"):
        if not limit(name):
            raise ImproperlyConfigured("Missing shared usage limit")
    policy = os.getenv("YAWN_ENROLLMENT")
    if policy not in ("closed", "invited", "open"):
        raise ImproperlyConfigured("Choose a registration policy")
    if not getattr(settings, "RECEIPT_FILE", None):
        raise ImproperlyConfigured("Missing shared deletion ledger")
    settings.MIDDLEWARE.insert(settings.MIDDLEWARE.index("pilot.boundary.local") + 1,
                               "enterprise.health.require_ledger")
    settings.ENROLLMENT = policy
    settings.SECRET_KEY = key
    settings.IMPORT_CIPHER = Fernet(queue)
    settings.SHARED_REHEARSAL = True
    settings.SESSION_COOKIE_NAME = "yawn_rehearsal"


def _serialize(cursor, lane):
    cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [_NAMESPACE, lane])


def registration_available(*, reserve=True):
    """Only the check in the creation transaction can reserve the final place."""
    from django.contrib.auth.models import User
    from .limits import limit

    cap = limit("ACCOUNTS")
    if cap is None:
        return True
    if reserve:
        if not connection.in_atomic_block:
            raise RuntimeError("Registration needs an atomic reservation")
        with connection.cursor() as cursor:
            _serialize(cursor, _REGISTRATION)
    return User.objects.filter(is_active=True).count() < cap


@transaction.atomic
def admit(lane, units, budget):
    """Every successful reservation lasts 60s. Use database time across replicas."""
    with connection.cursor() as cursor:
        _serialize(cursor, {"identity": _IDENTITY, "preview": _PREVIEW}[lane])
        cursor.execute("""DELETE FROM enterprise_admission
                          WHERE lane = %s AND at_time <= clock_timestamp() - interval '60 seconds'""", [lane])
        cursor.execute("SELECT COALESCE(sum(units), 0) FROM enterprise_admission WHERE lane = %s", [lane])
        if cursor.fetchone()[0] + units > budget:
            return False
        cursor.execute("INSERT INTO enterprise_admission (lane, units) VALUES (%s, %s)", [lane, units])
        return True


@contextmanager
def lease():
    # A dedicated unpooled connection owns the lock. Each completed poll sends
    # a harmless statement, advancing pg_stat_activity.state_change.
    with psycopg.connect(**connection.get_connection_params(), autocommit=True) as owner:
        acquired, = owner.execute("SELECT pg_try_advisory_lock(%s, %s)", (_NAMESPACE, _WORKER)).fetchone()
        if not acquired:
            raise RuntimeError("Worker already active")
        yield lambda: owner.execute("SELECT 1")


def ready():
    # Session and DB identities must match. A terminated worker loses the lock
    # immediately. A suspended process fails the freshness test after 30 s.
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT EXISTS (
                SELECT FROM pg_locks l JOIN pg_stat_activity a ON a.pid = l.pid
                WHERE l.locktype = 'advisory' AND l.granted AND l.mode = 'ExclusiveLock'
                  AND l.database = a.datid AND a.datname = current_database()
                  AND a.usename = current_user AND l.classid = %s AND l.objid = %s AND l.objsubid = 2
                  AND a.state_change >= clock_timestamp() - interval '30 seconds'
            )
        """, [_NAMESPACE, _WORKER])
        return cursor.fetchone()[0]
