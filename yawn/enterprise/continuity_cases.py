"""Injected service conditions for the disposable fixture in enterprise.continuity."""
from datetime import timedelta
import json
import os
from pathlib import Path
from time import time
from unittest.mock import patch
from uuid import UUID, uuid4

from cryptography.fernet import InvalidToken
from django.contrib.auth.models import User
from django.db import connection, transaction
from django.utils import timezone

from pilot import store
from . import jobs, recovery, retention
from .models import ImportJob, Membership, Workspace
from .recovery import require


def interrupted_import():
    user = User.objects.create_user("continuity@example.test")
    owner = Membership.objects.create(user=user, workspace=Workspace.objects.create(name="Continuity"), role="owner")
    raw = Path("examples/pilot/aster.csv").read_bytes()
    fields = dict(member=owner, generation=0, raw=raw, extension="csv", request_id=str(uuid4()))
    job = jobs.enqueue(**fields)
    require(jobs.enqueue(**fields).pk == job.pk and jobs._claim(owner).pk == job.pk, "Unexpected duplicate")
    # The process ends without publishing a result. Advance only this fixture's
    # queue and lease clocks so the next worker has a deterministic expired job.
    with transaction.atomic():
        store._workspace(owner, write=True)
        ImportJob.objects.filter(pk=job.pk).update(created=timezone.now() - timedelta(seconds=95),
                                                   lease=timezone.now() - timedelta(seconds=5))
    return dict(duplicate_ignored=True, expired_claim=True)


def accept_retry():
    owner = Membership.objects.get(user__username="continuity@example.test")
    job, = jobs.recent(owner)
    require(job.state == "ready" and job.attempts == 2, "Expected exactly one retry")
    revision = jobs.accept(owner, job.pk)
    require(jobs.accept(owner, job.pk).pk == revision.pk and len(list(store.history(owner))) == 1,
            "An acceptance was duplicated")
    return dict(attempts=job.attempts, accepted_once=True)


def recovery_conditions(reference):
    # Delete only the extra fixture after backup. Restore has to replay it.
    owner = Membership.objects.get(user__username="continuity@example.test")
    retention.erase(owner, owner.workspace.generation)
    recovery.checkpoint()
    original = recovery.materials(reference)
    absent = uuid4()
    try:
        recovery.verify(absent)
    except FileNotFoundError:
        pass
    else:
        raise RuntimeError("Missing archive accepted")
    try:
        with patch.object(recovery, "time", return_value=time() + recovery.MAX_AGE + 10):
            recovery.verify(reference)
    except recovery.Outdated:
        pass
    else:
        raise RuntimeError("Stale snapshot accepted")
    # Truncate a private *copy*. Never edit either original.
    with (recovery.vault() / f"{absent}.backup").open("xb") as out:
        out.write(original[1][:-8])
    try:
        recovery.verify(absent)
    except InvalidToken:
        pass
    else:
        raise RuntimeError("Incomplete copy accepted")

    source = connection.settings_dict["HOST"]
    quarantine = []

    def interrupted(replayed):
        destination = Path(connection.settings_dict["HOST"])
        require(replayed and str(destination) != source, "Missing replay or source not isolated")
        require(not Membership.objects.exclude(role="owner").exists()
                and not Membership.objects.filter(can_export=True).exists()
                and not User.objects.filter(is_staff=True).exists(), "Privilege returned")
        quarantine.append(destination)
        raise InterruptedError("Stop after replay before evidence can be released")

    try:
        recovery.verify(reference, interrupted)
    except InterruptedError:
        pass
    else:
        raise RuntimeError("Interrupted verification returned success")
    require(len(quarantine) == 1 and not quarantine[0].exists() and connection.settings_dict["HOST"] == source
            and recovery.materials(reference) == original and not list(store.history(owner)),
            "Interruption left unsafe state")
    return dict(missing_refused=True, truncated_copy_refused=True, stale_clock_refused=True,
                interrupted_target_discarded=True, revoked_access_absent=True, erasure_replayed=True)


def run(action, reference=None):
    root = Path.cwd().resolve()
    require(os.environ.get("YAWN_DISPOSABLE") == str(root) and not (root / ".git").exists()
            and not (root.parent / ".git").exists()
            and (root.parent / ".continuity").read_text() == str(root),
            "Only run inside the disposable annual continuity exercise")
    os.umask(0o077)
    if action == "interrupt":
        result = interrupted_import()
    elif action == "accept":
        result = accept_retry()
    elif action == "restore":
        result = recovery_conditions(UUID(reference))
    else:
        raise ValueError("Unknown exercise")
    print(json.dumps(result))
