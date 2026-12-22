"""Operator-only local snapshot and restore verification. Never restore in place."""
import argparse
from contextlib import contextmanager, closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory, NamedTemporaryFile
from time import monotonic, time
from uuid import UUID, uuid4

from cryptography.fernet import Fernet
from django.conf import settings
from django.db import connection
from django.test import override_settings

# Trusted small synthetic datasets only. No mail, local passwords, sessions,
# invitation tokens, job contents or server keys accompany the archive.
EXCLUDED = ("django_session", "enterprise_importjob", "enterprise_invitation")
LIMIT = 64 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def pg(socket, *args, body=None):
    """Ignore ambient PG credentials and destinations, including service files."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(PGHOST=str(socket), PGPORT="5432", PGPASSFILE=os.devnull)
    run = subprocess.run(args, input=body, env=env, capture_output=True, timeout=90)
    require(run.returncode == 0, f"{args[0]} failed in local recovery")
    return run.stdout


def vault():
    return settings.STATE.parent / "recovery"


class Outdated(RuntimeError):
    """Reconciliation found a different accepted revision inventory."""


def inventory():
    """Opaque comparison of immutable revision identity, evidence and amounts."""
    from pilot import store
    from .models import Membership, Workspace
    owners = list(Membership.objects.filter(role="owner").order_by("workspace_id"))
    require(len(owners) == Workspace.objects.count(), "Every business requires an owner")
    digest = hashlib.sha256()
    count = 0
    for owner in owners:
        for row in store.history(owner):
            digest.update(json.dumps([row.workspace_id, row.pk, row.version, row.data],
                                     sort_keys=True, separators=(",", ":")).encode())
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
    controls = settings.STATE.parent / "recovery-control"
    controls.mkdir(mode=0o700, exist_ok=True)
    require(not controls.is_symlink() and not controls.stat().st_mode & 0o077,
            "Private checkpoint directory required")
    data = dict(lineage=retention.lineage(), inventory=inventory(), receipts=receipts(),
                captured=time())
    cipher = Fernet((settings.STATE / "recovery.key").read_bytes())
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
    key = settings.STATE / "recovery.key"
    if not key.exists():
        require(not any(folder.glob("*.backup")), "Existing archive key missing")
        with key.open("xb") as output:
            output.write(Fernet.generate_key())
    cipher = Fernet(key.read_bytes())
    reference = uuid4()
    meta = dict(version=1, reference=str(reference), lineage=retention.lineage(), started=time())
    host = connection.settings_dict["HOST"]
    require(Path(host).is_absolute(), "Local Unix socket required")
    data = pg(host, "pg_dump", "--format=custom", "--no-password",
              *(f"--exclude-table-data=public.{name}" for name in EXCLUDED), "spend")
    require(0 < len(data) <= LIMIT, "Outside the small rehearsal archive limit")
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
    # Verification must work during a source database outage.
    ledger = (settings.STATE / "deletions.sqlite3").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(ledger, uri=True)) as source, \
            closing(sqlite3.connect(root / "deletions.sqlite3")) as dest:
        source.backup(dest)
    original = connection.settings_dict["HOST"]
    require(not connection.in_atomic_block and str(root) != original, "Separate target required")
    connection.close()
    connection.settings_dict["HOST"] = str(root)
    try:
        with override_settings(STATE=root, OPS_PATH=None):
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_user")
                require(cursor.fetchone() == ("reader_writer",) and
                        connection.connection.info.host == str(root), "Wrong restore connection")
            yield
    finally:
        connection.close()
        connection.settings_dict["HOST"] = original


def verify(reference, inspect=None):
    """Prove recovery in quarantine. No promotion or replacement of the source."""
    from django.contrib.auth.models import User
    from django.contrib.sessions.models import Session
    from . import retention
    from .models import Invitation, Membership

    started = monotonic()
    path = vault() / f"{UUID(str(reference))}.backup"
    require(path.stat().st_size <= 2 * LIMIT, "Archive too large")
    cipher = Fernet((settings.STATE / "recovery.key").read_bytes())
    header, data = cipher.decrypt(path.read_bytes()).split(b"\n", 1)
    meta = json.loads(header)
    control = settings.STATE.parent / "recovery-control" / "current"
    expected = json.loads(cipher.decrypt(control.read_bytes()))
    require(meta["version"] == 1 and meta["reference"] == str(reference)
            and meta["lineage"] == expected["lineage"], "Archive identity mismatch")
    age = time() - meta["started"]
    with isolated_cluster() as root:
        pg(root, "pg_restore", "--single-transaction", "--exit-on-error", "--no-password",
           "--dbname=spend", body=data)
        with target(root):
            require(retention.lineage() == meta["lineage"], "Restored identity mismatch")
            require(receipts() == expected["receipts"], "Reconcile the current deletion ledger")
            # This target has no HTTP listener. No snapshot-era identity may
            # regain access. Owners remain only for tenant-scoped reconciliation.
            User.objects.update(password="!", is_active=False)
            Membership.objects.filter(role="reviewer").delete()
            require(not Session.objects.exists() and not Invitation.objects.exists(),
                    "Transient access records present")
            # A dedicated temporary role-free inspection is unnecessary. Count
            # the excluded job table via the isolated cluster's local operator.
            count = pg(root, "psql", "-XAt", "-d", "spend", "-c",
                       "SELECT count(*) FROM enterprise_importjob")
            require(count.strip() == b"0", "Transient imports present")
            with connection.cursor() as cursor:
                cursor.execute("SELECT count(*) FROM pg_class WHERE relname IN "
                               "('enterprise_revision','enterprise_importjob') "
                               "AND relrowsecurity AND relforcerowsecurity")
                require(cursor.fetchone() == (2,), "Missing restored row policies")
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
            if inspect:
                inspect(blocked)
            User.objects.update(is_active=False)
            require(not User.objects.filter(is_active=True).exists(), "Target still active")
            elapsed = monotonic() - started
    return dict(restore_seconds=round(elapsed, 3), snapshot_age_seconds=round(age, 3),
                deletion_replay=blocked, promoted=False,
                matched_periods=expected["inventory"]["records"])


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
