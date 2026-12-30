"""Prepare an isolated backup generation and advertise it only after a full restore."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import monotonic
from uuid import UUID, uuid4

from django.conf import settings

from . import recovery
from .cold_recovery import configure, write_new
from .recovery import CUSTODY, require


def roots():
    from .retention import receipt_path

    require(settings.RECEIPT_FILE and all(os.environ.get(key) for key in CUSTODY),
            "Configure separate custody for the archive, key, checkpoint and receipt ledger")
    return recovery.private_roots([os.environ[key] for key in CUSTODY],
                                  [settings.STATE.resolve(), receipt_path().parent])


@contextmanager
def select(paths, generation, *, create=False):
    """A new generation never reuses any part of the last one."""
    require(isinstance(generation, UUID), "Use a generated backup reference")
    original = {key: os.environ[key] for key in CUSTODY}
    children = [path / str(generation) for path in paths]
    if create:
        for child in children:
            child.mkdir(mode=0o700)
    recovery.private_roots(children, [settings.STATE.resolve()])
    try:
        os.environ.update(dict(zip(CUSTODY, map(str, children))))
        yield children
    finally:
        os.environ.update(original)


def marker(path):
    info = path.lstat()
    require(path.is_file() and not path.is_symlink() and not info.st_mode & 0o077
            and info.st_uid == os.getuid() and info.st_nlink == 1 and info.st_size == 36,
            "Invalid generation reference")
    return UUID(path.read_text(encoding="ascii"))


def _publish(controls, generation):
    # The pointer is only a discovery hint, never a substitute for restore verification.
    with NamedTemporaryFile(dir=controls, delete=False) as file:
        file.write(str(generation).encode("ascii"))
        file.flush()
        os.fsync(file.fileno())
    os.replace(file.name, controls / "latest-verified")
    directory = os.open(controls, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def source_inventory():
    from django.db import connection
    from . import readiness

    require(readiness.schema_current() and all(readiness.isolation().values()), "Check migrations and grants")
    with connection.cursor() as cursor:
        # Detect connected peers even when idle. The operator must also keep
        # workers, web processes and publishers stopped between observations.
        cursor.execute("""SELECT count(*) FROM pg_stat_activity WHERE datname=current_database()
                          AND pid<>pg_backend_pid()""")
        require(cursor.fetchone() == (0,), "Disconnect all other database clients")
    return recovery.audit_inventory(), recovery.inventory(), recovery.receipts()


def create():
    paths = roots()
    generation = uuid4()
    started = monotonic()
    fd = os.open(paths[2] / ".set.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        baseline = source_inventory()
        with select(paths, generation, create=True) as (_, _, controls):
            reference = recovery.snapshot()
            result = recovery.verify(reference)
            elapsed = monotonic() - started
            require(result["promoted"] is False and elapsed <= recovery.MAX_AGE
                    and baseline == source_inventory(), "Source changed or check expired")
            write_new(controls / "verified", str(reference).encode("ascii"))
        _publish(paths[2], generation)
    return dict(result, generation=str(generation), snapshot_and_check_seconds=round(elapsed, 3))


def recheck(generation):
    paths = roots()
    with select(paths, generation) as (_, _, controls):
        reference = marker(controls / "verified")
        result = recovery.verify(reference)
    return dict(result, generation=str(generation))


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("create").add_argument("--writers-stopped", action="store_true", required=True)
    commands.add_parser("verify").add_argument("generation", type=UUID)
    args = cli.parse_args()
    if (os.getenv("YAWN_ENV", "local") != "local" or os.getenv("DJANGO_SETTINGS_MODULE")
            or not os.getenv("YAWN_RECEIPTS_FILE")):
        cli.error("Use a clean local environment with an independent receipt ledger")
    try:
        if args.action == "create":
            import django
            os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
            django.setup()
            evidence = create()
        else:
            with TemporaryDirectory() as empty:
                configure(Path(empty))
                evidence = recheck(args.generation)
    except Exception as exc:
        print(json.dumps(dict(event="backup_refused", reason=type(exc).__name__, promoted=False)))
        return 1
    print(json.dumps(dict(event="generation_verified", **evidence)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
