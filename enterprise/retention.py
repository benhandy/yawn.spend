"""Deletion receipts outside PostgreSQL for this one local cluster lineage.

A receipt carries only a workspace ID and random audit reference. A crash
between databases leaves an explicit pending decision, never an assumed erase.
"""
from pathlib import Path
import sqlite3
from uuid import uuid4
from contextlib import closing, contextmanager

from django.conf import settings
from django.db import connection, transaction
from pilot import store
from .models import Audit, Membership, Workspace


def lineage():
    with connection.cursor() as cursor:
        cursor.execute("SELECT lineage FROM enterprise_recovery_root")
        return str(cursor.fetchone()[0])


def initialize():
    """Only called on first migration from the pre-lineage schema."""
    path = Path(settings.STATE) / "deletions.sqlite3"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS receipts "
                   "(business INTEGER PRIMARY KEY, reference TEXT, confirmed INTEGER)")
        db.execute("CREATE TABLE IF NOT EXISTS origin (lineage TEXT PRIMARY KEY)")
        if db.execute("SELECT count(*) FROM origin").fetchone()[0]:
            raise RuntimeError("Refusing to rebind an existing ledger")
        # Never bless an absent/incomplete Phase 3 ledger on upgrade.
        for business in Audit.objects.filter(action__startswith="Deletion receipt ").values_list(
                "workspace_id", flat=True).distinct():
            if not db.execute("SELECT 1 FROM receipts WHERE business=?", (business,)).fetchone():
                raise RuntimeError("Missing legacy receipt. Reconcile before upgrading.")
        db.execute("INSERT INTO origin VALUES (?)", (lineage(),))


@contextmanager
def ledger():
    path = (Path(settings.STATE) / "deletions.sqlite3").resolve()
    # mode=rw prevents an absent file from being silently recreated.
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
        if db.execute("SELECT lineage FROM origin").fetchall() != [(lineage(),)]:
            raise RuntimeError("Deletion ledger does not match database lineage.")
        yield db


def _confirm(db, business, reference):
    with db:
        db.execute("UPDATE receipts SET confirmed=1 WHERE business=? AND reference=?",
                   (business, reference))


def erase(member, generation, *, pilot_version=None):
    reference = "Deletion receipt " + uuid4().hex
    business = member.workspace_id
    with ledger() as db:
        with transaction.atomic(durable=True):
            if pilot_version is not None:
                current = store._workspace(member, write=True)
                if current.pilot.get("version", 0) != pilot_version:
                    raise store.Conflict
            store.erase(member, generation)
            Audit.objects.create(workspace_id=business, actor_id=member.user_id, action=reference)
            with db:
                db.execute("INSERT INTO receipts VALUES (?, ?, 0) "
                           "ON CONFLICT(business) DO UPDATE SET reference=excluded.reference, confirmed=0",
                           (business, reference))
        _confirm(db, business, reference)


def check(*, replay=False):
    """Run before serving. Only an explicit offline command may erase restored rows."""
    with ledger() as db:
        for business, reference, confirmed in db.execute("SELECT * FROM receipts").fetchall():
            if Audit.objects.filter(workspace_id=business, action=reference).exists():
                if not confirmed:
                    _confirm(db, business, reference)
                continue
            if not confirmed:
                raise RuntimeError("Unconfirmed deletion. Reconcile the offline receipt before startup.")
            if not replay:
                raise RuntimeError("Restored history requires offline deletion replay before startup.")
            with transaction.atomic():
                workspace = Workspace.objects.select_for_update().get(pk=business)
                owner = Membership.objects.get(workspace=workspace, role="owner")
                store.erase(owner, workspace.generation)
                Audit.objects.create(workspace=workspace, action=reference)
