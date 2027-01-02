"""Deletion receipts outside PostgreSQL for this one local cluster lineage.

A receipt carries only a workspace ID and random audit reference. A crash
between databases leaves an explicit pending decision, never an assumed erase.
"""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from uuid import uuid4
from contextlib import closing, contextmanager

from django.conf import settings
from django.db import connection, transaction
from pilot import store
from .models import DirectoryWatermark, BriefIssue, CloseEvent, ReviewCase, CaseEvent, CaseResponse
from .models import AgentPlan, Audit, BudgetEvent, CostReview, ImportJob, Invitation, Membership, UsageSource, Workspace

CLOSED = "Deletion receipt closed "


def lineage():
    with connection.cursor() as cursor:
        cursor.execute("SELECT lineage FROM enterprise_recovery_root")
        return str(cursor.fetchone()[0])


def receipt_path():
    local = Path(settings.STATE) / "deletions.sqlite3"
    mounted = getattr(settings, "RECEIPT_FILE", None)
    if mounted is None:
        return local.resolve()
    path = Path(mounted)
    if (not path.is_absolute() or path.is_symlink() or not path.is_file() or local.exists()
            or path.resolve().is_relative_to(Path(settings.STATE).resolve())
            or path.stat().st_mode & 0o077 or path.parent.stat().st_mode & 0o077):
        raise RuntimeError("An independent private receipt file is required")
    return path.resolve()


def initialize():
    """Only called on first migration from the pre-lineage schema."""
    if getattr(settings, "RECEIPT_FILE", None) is not None:
        raise RuntimeError("Initialize on an empty cluster before moving receipts")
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
    path = receipt_path()
    # mode=rw prevents an absent file from being silently recreated.
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
        if db.execute("SELECT lineage FROM origin").fetchall() != [(lineage(),)]:
            raise RuntimeError("Deletion ledger does not match database lineage.")
        yield db


def _confirm(db, business, reference):
    with db:
        db.execute("UPDATE receipts SET confirmed=1 WHERE business=? AND reference=?",
                   (business, reference))


def closure_state(workspace):
    """Called under the workspace lock for both billing erasure and full closure."""
    changed = AgentPlan.objects.filter(workspace=workspace).values_list("updated", flat=True).first()
    revision = BudgetEvent.objects.filter(workspace=workspace).order_by("-pk").values_list("pk", flat=True).first()
    state = [
        revision, UsageSource.objects.filter(workspace=workspace).values_list("version", flat=True).first(),
        workspace.pilot.get("version", 0), str(changed),
        list(ImportJob.objects.filter(workspace=workspace).order_by("pk").values_list("pk", "state")),
        [model.objects.filter(watch_id=workspace.pk).order_by("-pk").values_list("pk", flat=True).first()
         for model in (CostReview, BriefIssue, CloseEvent, ReviewCase, CaseEvent, CaseResponse)],
        list(Membership.objects.filter(workspace=workspace).order_by("pk").values_list("pk", flat=True)),
        list(Invitation.objects.filter(workspace=workspace).order_by("pk").values_list("pk", flat=True)),
    ]
    return sha256(json.dumps(state, default=str).encode()).hexdigest()


def inventory(workspace):
    """Summarize monitoring evidence separately from saved statements."""
    event = BudgetEvent.objects.filter(workspace=workspace).order_by("-pk").first()
    source = UsageSource.objects.filter(workspace=workspace).first()
    return dict(
        budget=event.snapshot.get("policy") if event else None,
        revision=event.pk if event else None,
        days=len(event.snapshot.get("rows", [])) if event else 0,
        connected=bool(source), queued=bool(source and source.queued),
        imports=ImportJob.objects.filter(workspace=workspace).exclude(state="saved").count(),
        close_events=CloseEvent.objects.filter(watch_id=workspace.pk).count(),
        issues=BriefIssue.objects.filter(watch_id=workspace.pk).count(),
        cases=ReviewCase.objects.filter(watch_id=workspace.pk).count(),
        reviews=CostReview.objects.filter(watch_id=workspace.pk).count(),
        plan=AgentPlan.objects.filter(workspace=workspace).exists(),
    )


def _close(business):
    DirectoryWatermark.objects.filter(workspace_id=business).delete()
    Invitation.objects.filter(workspace_id=business).delete()
    Membership.objects.filter(workspace_id=business).delete()
    Workspace.objects.filter(pk=business).update(name="", review_days=0, review_due=None)


def erase(member, generation, *, reviewed=None, closing=None):
    reference = (CLOSED if closing is not None else "Deletion receipt ") + uuid4().hex
    business = member.workspace_id
    with ledger() as db:
        with transaction.atomic(durable=True):
            expected = closing if closing is not None else reviewed
            if expected is not None and closure_state(store._workspace(member, write=True)) != expected:
                raise store.Conflict
            store.erase(member, generation)
            if closing is not None:
                _close(business)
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
                if reference.startswith(CLOSED):
                    _close(business)
                Audit.objects.create(workspace=workspace, action=reference)
