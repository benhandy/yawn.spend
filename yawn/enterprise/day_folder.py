"""Bounded journal of dated files. Re-read the complete prefix, never add deltas."""
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import os
import stat

from django.core.files.uploadedfile import SimpleUploadedFile

from . import watch_input
from .publish import day_name


def _stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _names(folder):
    names = []
    with os.scandir(folder) as entries:
        for index, entry in enumerate(entries):
            if index >= 382:
                raise ValueError("Keep at most 366 dated exports in this folder.")
            if entry.name.startswith(".publish-"):
                continue
            if not day_name(entry.name):
                raise ValueError("Use one YYYY-MM-DD.csv per complete day. Move unrelated files outside this folder.")
            names.append(entry.name)
    if len(names) > 366:
        raise ValueError("Keep at most 366 dated exports in this folder.")
    return sorted(names)


def read(folder, policy):
    """Return an ordered manifest digest and the validated combined snapshot."""
    initial = _stamp(os.fstat(folder))
    files = _names(folder)
    if not files:
        return None
    rows, stamps, manifest = [], {}, []
    start = date.fromisoformat(policy["start"])
    for i, name in enumerate(files):
        day = (start + timedelta(days=i)).isoformat()
        if day > policy["end"]:
            raise ValueError("Keep later cycles separate. Review the closing bill before starting another budget.")
        if name != day + ".csv":
            raise ValueError(f"Expected {day}.csv. Check for an earlier cycle or a missing day. Never guess zero.")
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=folder)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or info.st_uid != os.getuid() or info.st_mode & 0o022):
                raise PermissionError
            raw = stream.read(2049)
            if info.st_size != len(raw) or len(raw) > 2048 or not raw.endswith(b"\n"):
                raise ValueError(f"Replace {name} with a finished CSV up to 2 KiB ending in a newline.")
            stamps[name] = _stamp(info)
        try:
            values = watch_input.snapshot(SimpleUploadedFile(name, raw), dict(policy, start=day), canonical=True)
        except ValueError as exc:
            raise ValueError(f"{name} · {exc}") from None
        if len(values) != 1:
            raise ValueError(f"Keep only the total for {day} in {name}.")
        rows.extend(values)
        manifest.append([name, sha256(raw).hexdigest()])
    # An unstable set is transient. Reopen every entry on the next attempt.
    for name, stamp in stamps.items():
        if _stamp(os.stat(name, dir_fd=folder, follow_symlinks=False)) != stamp:
            raise OSError
    if _stamp(os.fstat(folder)) != initial:
        raise OSError
    digest = sha256(json.dumps(manifest, separators=(",", ":")).encode()).hexdigest()
    modified = datetime.fromtimestamp(max(s[3] for s in stamps.values()) / 1_000_000_000, timezone.utc)
    return rows, digest, modified.isoformat()
