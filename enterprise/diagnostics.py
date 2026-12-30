"""Operator CLI only. Fixed signals, counts and ages without tenant or financial fields."""
from datetime import datetime, timezone
import math
import shutil
import sqlite3

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Min

from pilot import store
from . import ops, recovery
from .models import ImportJob, Membership


def queue(now):
    counts = dict(queued=0, running=0, failed=0, held=0)
    oldest = None
    for owner in Membership.objects.filter(role="owner").order_by("workspace_id").iterator(chunk_size=100):
        with transaction.atomic():
            rows = ImportJob.objects.filter(workspace=store._workspace(owner), state__in=counts)
            for entry in rows.values("state").annotate(total=Count("pk"), first=Min("created")):
                state = entry["state"]
                counts[state] += entry["total"]
                if state in ("queued", "running") and (not oldest or entry["first"] < oldest):
                    oldest = entry["first"]
    return dict(counts, oldest_incomplete_seconds=max(0, int((now-oldest).total_seconds())) if oldest else 0)


def storage(now):
    result = {"freshness_verified": False}
    try:
        result["free_mib"] = shutil.disk_usage(settings.STATE).free // 2**20
        archives, keys, checkpoints = recovery.custody()
        candidates = archives.glob("*.backup")
        pointer = checkpoints / "latest-verified"
        if pointer.exists() or pointer.is_symlink():
            from .backup_set import marker
            # A verified generation takes precedence over unrelated loose backups.
            # Read only references and filesystem metadata. No private key contents.
            generation = str(marker(pointer))
            archives, keys, checkpoints = recovery.private_roots(
                [p / generation for p in (archives, keys, checkpoints)], [settings.STATE.resolve()])
            reference = marker(checkpoints / "verified")
            key = keys / "recovery.key"
            recovery.require(key.is_file() and not key.is_symlink() and not key.stat().st_mode & 0o077,
                             "Missing private key")
            result["generation_present"] = True
            candidates = [archives / f"{reference}.backup"]
        for name, files in (("archive", candidates), ("checkpoint", [checkpoints / "current"])):
            modified = max((p.stat().st_mtime for p in files if not p.is_symlink() and p.is_file()), default=None)
            result[name + "_file_age_seconds"] = math.floor(now.timestamp()-modified) if modified is not None else None
    except (RuntimeError, OSError, ValueError):
        result["storage_unavailable"] = True
    return result


def report(checks):
    now = datetime.now(timezone.utc)
    disk = storage(now)
    actions = []
    if disk.get("free_mib", 0) < 512:
        actions.append("check_storage_before_import")
    for key in ("archive_file_age_seconds", "checkpoint_file_age_seconds"):
        if disk.get(key) is None or not 0 <= disk[key] <= recovery.MAX_AGE:
            actions.append("check_snapshot_and_checkpoint")
            break
    if not checks.get("worker"):
        actions.append("check_worker_lease")
    if not checks.get("deletion_ledger"):
        actions.append("reconcile_deletion_receipts_offline")
    stats = {}
    try:
        if settings.OPS_PATH is not None:
            stats = ops.summary(settings.OPS_PATH)
            actions.extend(ops.alerts(settings.OPS_PATH))
    except (sqlite3.Error, OSError):
        actions.append("counters_unavailable")
    jobs = None
    if all(checks.get(k) for k in ("row_policies", "runtime_role", "migrations", "deletion_ledger")):
        try:
            jobs = queue(now)
            if jobs["oldest_incomplete_seconds"] > 60:
                actions.append("inspect_import_backlog")
        except Exception:
            actions.append("queue_probe_unavailable")
    else:
        actions.append("keep_service_offline")
    return dict(imports=jobs, local_storage=disk, last_24_utc_buckets=stats, signals=actions)
