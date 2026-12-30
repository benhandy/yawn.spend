"""Operator-only local snapshot and restore verification. Never restore in place."""
import argparse
from contextlib import contextmanager, closing
import hashlib
import json
import math
import os
import selectors
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory, NamedTemporaryFile
from time import monotonic, time
from uuid import UUID, uuid4

from cryptography.fernet import Fernet
from django.conf import settings
from django.db import connection, transaction
from django.test import override_settings

# Trusted small synthetic datasets only. No mail, sessions,
# invitation tokens, job contents or server keys are issued for recovery.
# The dump includes auth_user fields and any password hashes. Protect it accordingly.
# Accepted rows and their provenance live in BudgetEvent. Restoring a live
# directory binding or an unapproved preview would revive an old permission.
EXCLUDED = ("django_session", "auth_user_groups", "auth_user_user_permissions", "auth_group_permissions",
            "auth_group", "enterprise_importjob", "enterprise_invitation",
            "enterprise_admission", "enterprise_usagesource", "enterprise_managedidentity", "enterprise_deliverybox",
            "enterprise_inboxobject", "enterprise_directorywatermark")
LIMIT = 64 * 1024 * 1024
MAX_AGE = 900
CUSTODY = ("YAWN_ARCHIVES", "YAWN_RECOVERY_KEYS", "YAWN_CHECKPOINTS")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def _pg_env(socket):
    """Ignore ambient PG credentials and destinations, including service files."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(PGHOST=str(socket), PGPORT="5432", PGPASSFILE=os.devnull)
    return env


def pg(socket, *args, body=None):
    run = subprocess.run(args, input=body, env=_pg_env(socket), capture_output=True, timeout=90)
    require(run.returncode == 0, f"{args[0]} failed in local recovery")
    return run.stdout


def _bounded_dump(socket, command, timeout=90):
    """Stop on the first byte past the limit. No plaintext spool or raw stderr."""
    deadline = monotonic() + timeout
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, env=_pg_env(socket)) as child:
        try:
            data = bytearray()
            with selectors.DefaultSelector() as ready:
                ready.register(child.stdout, selectors.EVENT_READ)
                while True:
                    remaining = deadline - monotonic()
                    require(remaining > 0 and ready.select(remaining), "Snapshot timed out")
                    chunk = os.read(child.stdout.fileno(), min(65536, LIMIT - len(data) + 1))
                    if not chunk:
                        break
                    data.extend(chunk)
                    require(len(data) <= LIMIT, "Outside the small rehearsal archive limit")
            require(data and child.wait(timeout=max(0, deadline - monotonic())) == 0, "Snapshot failed")
            return bytes(data)
        finally:
            if child.poll() is None:
                child.kill()


def custody():
    """Optional local split layout. Never mix explicit locations and defaults."""
    state = settings.STATE.resolve()
    if not any(name in os.environ for name in CUSTODY):
        return state.parent / "recovery", state, state.parent / "recovery-control"
    return private_roots([os.environ.get(name, "") for name in CUSTODY], [state])


def private_roots(folders, exclude):
    paths = []
    for folder in folders:
        path = Path(folder)
        require(path.is_absolute() and path.is_dir() and not path.is_symlink()
                and path.stat().st_uid == os.getuid() and not path.stat().st_mode & 0o077,
                "Configure three absolute private custody directories")
        resolved = path.resolve()
        for other in [*exclude, *paths]:
            require(not resolved.is_relative_to(other) and not other.is_relative_to(resolved),
                    "Keep custody directories separate from each other and application state")
        paths.append(resolved)
    return tuple(paths)


def vault():
    return custody()[0]


def key_path():
    path = custody()[1] / "recovery.key"
    require(not path.is_symlink() and (not path.exists() or
            (path.is_file() and not path.stat().st_mode & 0o077)), "Private recovery key required")
    return path


class Outdated(RuntimeError):
    """Reconciliation or freshness failed."""


def freshness(started, captured, now):
    if not (all(math.isfinite(t) for t in (started, captured, now))
            and now - MAX_AGE <= started <= captured <= now):
        raise Outdated("Archive or checkpoint outside the 15-minute window. Keep recovery offline.")
    return now - started, now - captured


def audit_inventory():
    """Exact snapshot-time activity, checked before offline deletion replay adds events."""
    from .models import Audit
    digest, count = hashlib.sha256(), 0
    rows = Audit.objects.order_by("pk").values_list(
        "pk", "workspace_id", "actor_id", "actor_seat", "subject_seat", "action", "created")
    for row in rows.iterator(chunk_size=500):
        digest.update(json.dumps(row, default=str, separators=(",", ":")).encode() + b"\n")
        count += 1
    return {"events": count, "digest": digest.hexdigest()}


def inventory():
    """Opaque comparison of immutable revision identity, evidence and amounts."""
    from pilot import store
    from .models import AgentPlan, Audit, BudgetEvent, BudgetWatch, CostReview, Membership, Workspace
    from .models import BriefIssue, CloseEvent, ReviewCase, CaseEvent, CaseResponse
    from .retention import CLOSED
    owners = list(Membership.objects.filter(role="owner").order_by("workspace_id"))
    closed = Audit.objects.filter(action__startswith=CLOSED).values("workspace_id")
    require(not Membership.objects.filter(workspace_id__in=closed).exists()
            and not Workspace.objects.filter(pk__in=closed).exclude(name="").exists()
            and len(owners) == Workspace.objects.exclude(pk__in=closed).count(),
            "Every open business requires an owner and every closed business a tombstone")
    digest = hashlib.sha256()
    count = 0
    for owner in owners:
        workspace = owner.workspace
        policy = {f.name: f.value_from_object(workspace) for f in workspace._meta.concrete_fields
                  if f.name != "generation"}
        digest.update(json.dumps([owner.user_id, policy], sort_keys=True, default=str).encode())
        with transaction.atomic():
            plan = AgentPlan.objects.filter(workspace=store._workspace(owner)).values().first()
            if plan:
                digest.update(json.dumps(plan, sort_keys=True, default=str).encode())
            for model in (BudgetWatch, BudgetEvent, CostReview, BriefIssue, CloseEvent, ReviewCase, CaseEvent, CaseResponse):
                where = dict(watch_id=workspace.pk) if model not in (BudgetEvent, BudgetWatch) else dict(workspace=workspace)
                rows = model.objects.filter(**where).order_by("pk").values().iterator(chunk_size=1)
                for row in rows:
                    digest.update(json.dumps(row, sort_keys=True, default=str).encode())
        for row in store.history(owner):
            digest.update(json.dumps([row.workspace_id, row.pk, row.version, row.data,
                                      row.followup],
                                     sort_keys=True, separators=(",", ":")).encode())
            if row.close_check is not None:
                digest.update(json.dumps(row.close_check, sort_keys=True, separators=(",", ":")).encode())
            count += 1
    return dict(records=count, digest=digest.hexdigest())


def receipts():
    from .retention import ledger
    with ledger() as db:
        return [list(row) for row in db.execute(
            "SELECT business, reference, confirmed FROM receipts ORDER BY business")]


def checkpoint():
    """Freeze a separate reconciliation record while the source is authoritative."""
    from . import retention
    retention.check()
    controls = custody()[2]
    controls.mkdir(mode=0o700, exist_ok=True)
    require(not controls.is_symlink() and not controls.stat().st_mode & 0o077,
            "Private checkpoint directory required")
    data = dict(lineage=retention.lineage(), inventory=inventory(), receipts=receipts(),
                captured=time())
    cipher = Fernet(key_path().read_bytes())
    with NamedTemporaryFile(dir=controls, delete=False) as out:
        out.write(cipher.encrypt(json.dumps(data).encode()))
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, controls / "current")


def snapshot():
    """Use with writers stopped. Return a generated reference, never identifiers from input."""
    from . import retention
    retention.check()
    folder = vault()
    folder.mkdir(mode=0o700, exist_ok=True)
    require(not folder.is_symlink() and not folder.stat().st_mode & 0o077, "Private vault required")
    key = key_path()
    if not key.exists():
        require(not any(folder.glob("*.backup")) and not (custody()[2] / "current").exists(), "Existing archive key missing")
        with os.fdopen(os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as output:
            output.write(Fernet.generate_key())
            output.flush()
            os.fsync(output.fileno())
    cipher = Fernet(key.read_bytes())
    reference = uuid4()
    meta = dict(version=2, reference=str(reference), lineage=retention.lineage(), started=time(),
                audit=audit_inventory())
    host = connection.settings_dict["HOST"]
    require(Path(host).is_absolute(), "Local Unix socket required")
    data = _bounded_dump(host, ["pg_dump", "--format=custom", "--no-password",
                               *(f"--exclude-table-data=public.{name}" for name in EXCLUDED), "spend"])
    require(meta["audit"] == audit_inventory(), "Activity changed. Quiesce writers and retry.")
    sealed = cipher.encrypt(json.dumps(meta).encode() + b"\n" + data)
    with NamedTemporaryFile(dir=folder, delete=False) as out:
        out.write(sealed)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, folder / f"{reference}.backup")
    checkpoint()
    return reference


@contextmanager
def isolated_cluster():
    """Discard the entire loopback-disabled target after the check."""
    with TemporaryDirectory(prefix="spend-", dir="/tmp") as directory:
        root = Path(directory)
        db = str(root / "db")
        pg(root, "initdb", "-D", db, "-E", "UTF8", "--locale=C", "-A", "trust")
        pg(root, "pg_ctl", "-D", db, "-l", os.devnull, "-o",
           f"-k {root} -h '' -p 5432", "-w", "start")
        try:
            pg(root, "createuser", "-D", "-R", "-S", "workspace")
            pg(root, "createuser", "-D", "-R", "-S", "reader_writer")
            pg(root, "createdb", "-O", "workspace", "spend")
            yield root
        finally:
            pg(root, "pg_ctl", "-D", db, "-m", "fast", "-w", "stop")


@contextmanager
def target(root):
    """Process-local switch in the standalone verifier, never in the WSGI app."""
    from . import retention
    # Verification must work during a source database outage.
    ledger = retention.receipt_path().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(ledger, uri=True)) as source, \
            closing(sqlite3.connect(root / "deletions.sqlite3")) as dest:
        source.backup(dest)
    original = connection.settings_dict["HOST"]
    require(not connection.in_atomic_block and str(root) != original, "Separate target required")
    connection.close()
    connection.settings_dict["HOST"] = str(root)
    try:
        with override_settings(STATE=root, OPS_PATH=None, RECEIPT_FILE=None):
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_user")
                require(cursor.fetchone() == ("reader_writer",) and
                        connection.connection.info.host == str(root), "Wrong restore connection")
            yield
    finally:
        connection.close()
        connection.settings_dict["HOST"] = original


def materials(reference):
    """Read only bounded, private, single-link regular files."""
    paths = (key_path(), vault() / f"{UUID(str(reference))}.backup", custody()[2] / "current")
    for path, limit in zip(paths, (128, 2 * LIMIT, LIMIT)):
        info = path.lstat()
        require(not path.is_symlink() and path.is_file() and info.st_nlink == 1
                and info.st_uid == os.getuid() and not info.st_mode & 0o077
                and 0 < info.st_size <= limit, "Private recovery material required")
    return tuple(path.read_bytes() for path in paths)


def _isolate_access():
    """Keep only unusable owner coordinates for the scoped financial check."""
    from django.contrib.auth.models import User
    from .models import Membership
    User.objects.update(password="!", is_active=False, is_superuser=False, is_staff=False)
    Membership.objects.exclude(role="owner").delete()
    Membership.objects.update(directory_id=None, can_export=False)


def _monthly_counts(root):
    """Summarize the verified, post-erasure records across tenants. No source fields."""
    groups = {"cost_revisions": "costreview", "issued_copies": "briefissue",
              "close_events": "closeevent", "cases": "reviewcase", "findings": "caseresponse"}
    counts = ", ".join(f"(SELECT count(*) FROM enterprise_{table})" for table in groups.values())
    raw = pg(root, "psql", "-XAt", "-d", "spend", "-c", "SELECT " + counts)
    return dict(zip(groups, map(int, raw.strip().split(b"|")), strict=True))


def verify(reference, inspect=None):
    """Prove recovery in quarantine. No promotion or replacement of the source."""
    from django.contrib.auth.models import User
    from django.contrib.sessions.models import Session
    from . import readiness, retention
    from .models import Invitation, Membership

    started = monotonic()
    original = materials(reference)
    key, sealed, sealed_control = original
    cipher = Fernet(key)
    header, data = cipher.decrypt(sealed).split(b"\n", 1)
    meta = json.loads(header)
    expected = json.loads(cipher.decrypt(sealed_control))
    require(meta["version"] == 2 and meta["reference"] == str(reference)
            and meta["lineage"] == expected["lineage"], "Archive identity mismatch")
    age, checkpoint_age = freshness(meta["started"], expected["captured"], time())
    with isolated_cluster() as root:
        pg(root, "pg_restore", "--single-transaction", "--exit-on-error", "--no-password",
           "--dbname=spend", body=data)
        with target(root):
            require(readiness.schema_current(), "Use the matching release for recovery")
            require(retention.lineage() == meta["lineage"], "Restored identity mismatch")
            require(receipts() == expected["receipts"], "Reconcile the current deletion ledger")
            require(audit_inventory() == meta["audit"], "Snapshot activity differs. Keep recovery offline.")
            # This target has no HTTP listener. No snapshot-era identity may
            # regain access. Owners remain only for tenant-scoped reconciliation.
            _isolate_access()
            require(not Session.objects.exists() and not Invitation.objects.exists(),
                    "Transient access records present")
            # Check every excluded table as the disposable operator, outside RLS.
            counts = " + ".join(f"(SELECT count(*) FROM {table})" for table in EXCLUDED)
            count = pg(root, "psql", "-XAt", "-d", "spend", "-c", "SELECT " + counts)
            require(count.strip() == b"0", "Transient imports present")
            require(all(readiness.isolation().values()), "Unexpected restored role or row policy inventory")
            # Activate only internal owner rows with unusable passwords during
            # reconciliation. The temporary cluster is never served.
            owners = Membership.objects.filter(role="owner")
            User.objects.filter(pk__in=owners.values("user_id")).update(is_active=True)
            try:
                retention.check()
                blocked = False
            except RuntimeError:
                blocked = True
                retention.check(replay=True)
            retention.check()
            if inventory() != expected["inventory"]:
                raise Outdated("Accepted revisions differ from checkpoint. Keep recovery offline.")
            freshness(meta["started"], expected["captured"], time())
            monthly = _monthly_counts(root)
            if inspect:
                inspect(blocked)
            User.objects.update(is_active=False)
            require(not User.objects.filter(is_active=True).exists(), "Target still active")
            elapsed = monotonic() - started
    uri = retention.receipt_path().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as source:
        current = [list(row) for row in source.execute(
            "SELECT business, reference, confirmed FROM receipts ORDER BY business")]
        require(current == expected["receipts"] and source.execute(
            "SELECT lineage FROM origin").fetchall() == [(expected["lineage"],)],
            "Deletion ledger changed during verification")
    require(materials(reference) == original, "Checkpoint changed during verification")
    freshness(meta["started"], expected["captured"], time())
    return dict(checkpoint_age_seconds=round(checkpoint_age, 3), restore_seconds=round(elapsed, 3), snapshot_age_seconds=round(age, 3),
                deletion_replay=blocked, promoted=False, monthly=monthly,
                matched_periods=expected["inventory"]["records"], matched_audit_events=meta["audit"]["events"])


def main():
    import django
    os.umask(0o077)
    os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
    django.setup()
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("snapshot")
    commands.add_parser("checkpoint")
    commands.add_parser("verify").add_argument("reference", type=UUID)
    args = cli.parse_args()
    if args.action == "snapshot":
        print(snapshot())
    elif args.action == "checkpoint":
        checkpoint()
    else:
        print(json.dumps(verify(args.reference)))


if __name__ == "__main__":
    main()
