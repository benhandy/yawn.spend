"""Deletion receipts outside PostgreSQL for this one local cluster lineage.

A receipt carries only a workspace ID and random audit reference. A crash
between databases leaves an explicit pending decision, never an assumed erase.
"""
from pathlib import Path
import sqlite3
from uuid import uuid4
from contextlib import closing, contextmanager

from django.conf import settings
from django.db import transaction
from pilot import store
from .models import Audit, Membership, Workspace


@contextmanager
def ledger():
    with closing(sqlite3.connect(Path(settings.STATE) / "deletions.sqlite3")) as db:
        db.execute("CREATE TABLE IF NOT EXISTS receipts "
                   "(business INTEGER PRIMARY KEY, reference TEXT, confirmed INTEGER)")
        yield db


def _confirm(db, business, reference):
    with db:
        db.execute("UPDATE receipts SET confirmed=1 WHERE business=? AND reference=?",
                   (business, reference))


def erase(member, generation):
    reference = "Deletion receipt " + uuid4().hex
    business = member.workspace_id
    with ledger() as db:
        with transaction.atomic(durable=True):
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
