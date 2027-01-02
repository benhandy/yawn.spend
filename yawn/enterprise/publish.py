"""Local exporter handoff. Only the scheduled reader can accept financial evidence."""
import argparse
from contextlib import contextmanager
from datetime import date
import os
from pathlib import Path
import re
import secrets
import stat

FILES = {"csv": "usage.csv", "json": "costs.json"}
LIMIT = 65536
APP = Path(__file__).resolve().parents[1]
ROOT = APP / "private"
DEMO_SOURCES = APP.parent / "private/team-demo/sources"


def day_name(name):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\.csv", name):
        return False
    try:
        date.fromisoformat(name[:10])
    except ValueError:
        return False
    return True


@contextmanager
def folder(name, *, parent=None, create=False):
    if create:
        os.mkdir(name, mode=0o700, dir_fd=parent)
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise PermissionError
        yield fd
    finally:
        os.close(fd)


def read_finished(path, *, directory=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= LIMIT:
            raise ValueError
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(LIMIT + 1)
        after = os.stat(path, dir_fd=directory, follow_symlinks=False)
        if (len(data) != before.st_size or not os.path.samestat(before, after)
                or before.st_ctime_ns != after.st_ctime_ns or before.st_mtime_ns != after.st_mtime_ns):
            raise OSError
        return data
    finally:
        os.close(fd)


def publish(export, target):
    """Copy once from a finished local export. Never append or create a connection."""
    if day_name(export.name) and re.fullmatch("[a-f0-9]{32}", target.name):
        target = target / export.name
    root = target.parent.parent
    identity = target.parent.name
    if (root not in (ROOT / "enterprise/sources", DEMO_SOURCES)
            or not re.fullmatch("[a-f0-9]{32}", identity) or not (target.name in FILES.values() or day_name(target.name))
            or export.suffix.lower() != target.suffix or root.resolve() != root):
        raise ValueError
    with folder(root) as parent, folder(identity, parent=parent) as dest:
        data = read_finished(export)
        if day_name(target.name) and len(data) > 2048:
            raise ValueError
        if target.suffix == ".csv" and not data.endswith(b"\n"):
            raise ValueError
        try:
            existing = os.stat(target.name, dir_fd=dest, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            if (not stat.S_ISREG(existing.st_mode) or existing.st_nlink != 1
                    or existing.st_uid != os.getuid() or os.path.samestat(export.stat(), existing)):
                raise ValueError
        temporary = ".publish-" + secrets.token_hex(16)
        fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=dest)
        try:
            with os.fdopen(fd, "wb") as pending:
                pending.write(data)
                pending.flush()
                os.fsync(pending.fileno())
            os.replace(temporary, target.name, src_dir_fd=dest, dst_dir_fd=dest)
        except BaseException:
            os.unlink(temporary, dir_fd=dest)
            raise


def main():
    parser = argparse.ArgumentParser(description="Publish a finished fictional export to a local source.")
    parser.add_argument("export", type=Path)
    parser.add_argument("target", type=Path, help="Exact absolute file or day folder shown in Budget")
    args = parser.parse_args()
    try:
        publish(args.export, args.target)
    except (ValueError, OSError):
        parser.error("No handoff. Check the approved local path, permissions, format and 64 KiB limit. "
                     "Finish CSV files with a newline.")
    print("File published. Check Budget for validation and acceptance.")


if __name__ == "__main__":
    main()
