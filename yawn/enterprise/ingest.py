"""Read one bounded, atomically published snapshot per active watch.

The producer owns the file. Only a server-issued UUID and a fixed basename
ever enter the path. Discovery and publication share the workspace lock.
This deliberately small local reader must never be used for network I/O.
"""
from datetime import datetime, timedelta, timezone as dt_timezone
from hashlib import sha256
import json
import os
import secrets
import stat

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.utils import timezone

from pilot import store
from . import day_folder, inbox, ops, watch, watch_input, watch_math
from .freshness import next_read, utc
from .models import InboxObject, Membership, UsageSource
from .publish import FILES, LIMIT, folder as _folder

WAIT = "Publish a complete snapshot in the approved folder."
REJECTED = "Snapshot declined. Publish a replacement to continue."
RETRY = "Could not read a stable local file. Check the folder and permissions. A retry is scheduled."


def _scope(policy):
    return {key: policy.get(key, False) for key in watch.IDENTITY}


def _root():
    return settings.STATE / "sources"


def _prepare(source):
    try:
        _root().mkdir(mode=0o700, exist_ok=True)
        with _folder(_root()) as root, _folder(source.identity.hex, parent=root, create=True):
            pass
    except OSError:
        raise ValueError("Unable to create a private source folder. Check local storage.") from None


def _load(source):
    with _folder(_root()) as root, _folder(source.identity.hex, parent=root) as folder:
        name = FILES[source.kind]
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
        except FileNotFoundError:
            return None
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or info.st_mode & 0o022):
                raise PermissionError
            if info.st_size > LIMIT:
                raise ValueError("Use a snapshot of at most 64 KiB.")
            raw = stream.read(LIMIT + 1)
            after = os.stat(name, dir_fd=folder, follow_symlinks=False)
            if (len(raw) != info.st_size or not os.path.samestat(info, after)
                    or info.st_ctime_ns != after.st_ctime_ns or info.st_mtime_ns != after.st_mtime_ns):
                raise OSError
            return raw, datetime.fromtimestamp(info.st_mtime, dt_timezone.utc).isoformat()


def _delivery(source, policy):
    if source.kind == "days":
        with _folder(_root()) as root, _folder(source.identity.hex, parent=root) as folder:
            return day_folder.read(folder, policy)
    return _load(source)


def _parse(kind, raw, policy):
    if kind == "json":
        from . import cost_pages
        return cost_pages.parse(raw, policy)
    if not raw.endswith(b"\n"):
        raise ValueError("End the CSV with a newline and publish only a finished file.")
    return watch_input.snapshot(SimpleUploadedFile(FILES["csv" if kind == "inbox" else kind], raw), policy, canonical=True)


@transaction.atomic
def read(seat, *, now=None):
    workspace = store._workspace(seat)
    source = UsageSource.objects.filter(workspace=workspace).first()
    if not source:
        return dict(version=0, connected=False, warning="", history=[], stage=inbox.enabled())
    owner = Membership.objects.filter(workspace=workspace, pk=seat.pk, role="owner").exists()
    latest = source.history[0]
    warning = latest["detail"] if latest["status"] in ("paused", "waiting", "held", "retry", "review") else ""
    operator_paused = ops.paused()
    if operator_paused:
        warning = "The operator has paused imports. The last accepted result is historical."
    elif source.due and (now or timezone.now()) > source.due + timedelta(minutes=1):
        warning = "Source check overdue. Check the worker before relying on the last accepted result."
    is_inbox = source.kind == "inbox"
    return dict(connected=True, operator_paused=operator_paused, version=source.version,
                stage=inbox.enabled(), keyed=owner and is_inbox and bool(source.payload.publisher_hash),
                sequence=source.sequence, received=source.received,
                expires=source.received + inbox.TTL if owner and is_inbox and source.payload.envelope else None,
                automatic=source.automatic, kind=source.kind,
                paused=source.paused, checked=source.checked, due=source.due, success=source.success,
                status=latest["status"], detail=latest["detail"], warning=warning, cursor=source.cursor,
                history=source.history if owner else [], pending=_proposal(source).pending if owner else [],
                corrected=latest.get("corrected", False),
                rejected=owner and latest["detail"] == REJECTED,
                path=str(_root() / source.identity.hex / FILES.get(source.kind, "")) if owner and not is_inbox else "")


def _proposal(source):
    return source.payload if source.kind == "inbox" else source


def _fingerprint(rows):
    return sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def _record(source, seat, now, status, detail, *, digest="", revision=None, through="", corrected=False,
            rejecting=False):
    event = dict(status=status, detail=detail, digest=digest, revision=revision,
                 through=through, corrected=corrected)
    if source.kind == "inbox":
        event["sequence"] = source.sequence
        if status in ("accepted", "duplicate"):
            source.payload.envelope = b""
        if status in ("held", "review", "accepted", "duplicate"):
            source.queued = False
    # Keep the most recent declined proposal across polling errors, pauses
    # and log rotation. Only accepting new evidence retires this decision.
    previous = source.history[0] if source.history else {}
    if rejecting:
        event["declined"] = _fingerprint(_proposal(source).pending)
    elif previous.get("declined") and status != "accepted" and not (
            status == "review" and previous["declined"] == _fingerprint(_proposal(source).pending)):
        event["declined"] = previous["declined"]
    if not source.history or any(source.history[0].get(k) != v for k, v in event.items()):
        source.version = secrets.randbits(52) + 1
        source.history = [dict(event, at=now.isoformat()), *source.history[:19]]
        ops.audit(seat, "source." + status)
    if status != "review":
        _proposal(source).pending = []
    source.save()
    if source.kind == "inbox":
        source.payload.save()


def _retry(source, seat, now):
    source.failures = min(7, source.failures + 1)
    source.due = now + timedelta(minutes=min(60, 2 ** (source.failures - 1)))
    if source.kind == "inbox":
        if source.failures >= 5:
            return _record(source, seat, now, "held", inbox.QUARANTINE, digest=source.digest)
        # A manual approval can lose its read after the initial poll cleared
        # queued. Retry validation only, never carry consent across a failure.
        source.queued = True
        return _record(source, seat, now, "retry", "Inbox check failed. A retry is scheduled.")
    return _record(source, seat, now, "retry", RETRY)


def _sync(source, seat, state, now, *, approve=False, confirmed=False, reconsider=False, scheduled=False):
    policy = state["policy"]
    previous = source.history[0]
    source.checked = now
    source.due = next_read(policy, now, state["rows"][-1][0] if state["rows"] else "")
    digest = ""
    try:
        if source.kind == "inbox":
            # Idle polling never upgrades evidence or retries a quarantined object.
            if not source.payload.envelope or (scheduled and not source.queued):
                return source.save(update_fields=["checked", "due"])
            digest = source.digest
            loaded = inbox.load(source, now)
        else:
            loaded = _delivery(source, policy)
        if loaded is None:
            if source.success or _proposal(source).pending or approve:
                raise OSError
            return _record(source, seat, now, "waiting", WAIT)
        if source.kind == "days":
            rows, digest, modified = loaded
        else:
            raw, modified = loaded
            digest = sha256(raw).hexdigest()
            rows = _parse(source.kind, raw, policy)
        watch_math.evaluate(policy, rows, now.date())
        if not rows or len(rows) < len(state["rows"]):
            raise ValueError("Include every previously accepted day. Earlier evidence is unchanged.")
    except (OSError, OverflowError):
        return _retry(source, seat, now)
    except ValueError as error:
        # Validation holds end the streak of transient read failures.
        source.failures = 0
        return _record(source, seat, now, "held", str(error), digest=digest)

    source.failures = 0
    through = rows[-1][0]
    if reconsider and previous["digest"] != digest:
        raise store.Conflict
    if approve and (previous["digest"] != digest or rows != _proposal(source).pending):
        raise store.Conflict
    if rows == state["rows"]:
        source.cursor, source.success = through, now
        return _record(source, seat, now, "duplicate", "Matches accepted evidence. No charges added.",
                       digest=digest, revision=state["version"], through=through)
    records = _fingerprint(rows)
    corrected = rows[:len(state["rows"])] != state["rows"]
    if not approve and (reconsider or corrected or not source.automatic):
        if not reconsider and (previous.get("declined") == records or (
                previous["detail"] == REJECTED and previous["digest"] == digest)):
            return _record(source, seat, now, "held", REJECTED, digest=digest)
        _proposal(source).pending = rows
        detail = ("Prior daily amounts changed. Review the correction before accepting." if corrected
                  else "Review the new days before adding them to this budget.")
        return _record(source, seat, now, "review", detail, digest=digest, through=through, corrected=corrected)
    if corrected and not confirmed:
        raise ValueError("Check and confirm the correction before accepting.")
    provenance = dict(kind=source.kind, source=source.identity.hex, digest=digest, records=records,
                      modified=modified, publication=None, accepted=now.isoformat(), through=through,
                      automatic=not approve, corrected=corrected)
    if source.kind == "inbox":
        provenance.update(sequence=source.sequence, received=modified)
        provenance.pop("modified")  # A receipt is not the exporter’s file timestamp.
    new = watch.change(seat, state["version"], "import", dict(rows=rows, corrected=corrected),
                       now=now, provenance=provenance)
    source.cursor, source.success = through, now
    source.due = next_read(policy, now, through)
    return _record(source, seat, now, "accepted", "Correction accepted." if corrected else "Snapshot accepted.",
                   digest=digest, revision=new["version"], through=through, corrected=corrected)


def _enabled(source, seat, policy):
    return ((source.kind == "inbox") == inbox.enabled()
            and source.seat_id == seat.pk and source.scope == _scope(policy)
            and not (source.paused or policy.get("paused") or ops.paused()))


@transaction.atomic
def change(seat, budget_version, source_version, action, payload, *, now=None):
    workspace = store._workspace(seat, write=True)
    now = utc(now or timezone.now())
    source = UsageSource.objects.filter(workspace=workspace).first()
    state = watch.read(seat, history_limit=1)
    policy = state["policy"]
    if budget_version != state["version"] or source_version != (source.version if source else 0):
        raise store.Conflict
    if action == "connect" and state.get("native"):
        raise ValueError("Keep the original cost export for this cycle.")
    if action == "connect" and not source:
        if not policy or policy.get("synthetic") or policy["paused"] or ops.paused():
            raise ValueError("Create or resume a single-account budget before connecting.")
        kind = payload.get("kind")
        if inbox.enabled():
            if kind != "inbox":
                raise ValueError("Choose the private staging inbox.")
        elif (kind not in FILES and kind != "days") or (kind == "json" and policy["kind"] != "USD"):
            raise ValueError("Choose a supported file type. Costs require a USD budget.")
        if payload.get("complete") != "yes":
            raise ValueError("Confirm the scope and complete UTC days before connecting.")
        source = UsageSource(workspace=workspace, seat_id=seat.pk, scope=_scope(policy), kind=kind,
                             automatic=payload.get("automatic") == "yes", due=now)
        if kind == "inbox":
            source.payload = InboxObject(source=source)
        else:
            _prepare(source)
        ops.audit(seat, "source.automatic" if source.automatic else "source.manual")
        _record(source, seat, now, "waiting", inbox.WAIT if kind == "inbox" else WAIT)
    elif not source:
        raise ValueError("Connect an approved source first.")
    elif action == "disconnect":
        source.delete()
        ops.audit(seat, "source.disconnected")
    elif action in ("pause", "resume"):
        source.paused = action == "pause"
        source.due = None if source.paused or policy["paused"] else now
        if source.paused:
            _record(source, seat, now, "paused", "Source paused. The last accepted snapshot is historical.")
        else:
            if source.kind == "inbox":
                source.queued = bool(source.payload.envelope)
            if (source.kind == "inbox" and not source.queued and source.success and len(source.history) > 1
                    and source.history[0]["status"] == "paused"
                    and source.history[1]["status"] in ("accepted", "duplicate", "resumed")):
                _record(source, seat, now, "resumed", "Resumed. Accepted dates are unchanged.")
            else:
                _record(source, seat, now, "waiting", inbox.WAIT if source.kind == "inbox" else WAIT)
    elif not _enabled(source, seat, policy):
        raise ValueError("Check the connection and resume monitoring before importing.")
    elif action == "key" and source.kind == "inbox":
        if source.payload.publisher_hash and payload.get("rotate") != "yes":
            raise ValueError("Confirm replacement of the publisher key first.")
        key = inbox.issue(source)
        ops.audit(seat, "source.publisher_key")
        _record(source, seat, now, "waiting", inbox.WAIT)
        return {"key": key}
    elif action == "refresh":
        _sync(source, seat, state, now)
    elif action == "reconsider" and source.history[0]["detail"] == REJECTED:
        _sync(source, seat, state, now, reconsider=True)
    elif action == "accept" and _proposal(source).pending:
        _sync(source, seat, state, now, approve=True, confirmed=payload.get("corrected") == "yes")
    elif action == "reject" and _proposal(source).pending:
        _record(source, seat, now, "held", REJECTED, digest=source.history[0]["digest"], rejecting=True)
    else:
        raise ValueError("Choose an available source action.")
    return read(seat, now=now)


@transaction.atomic
def tick(seat, *, now=None):
    workspace = store._workspace(seat, write=True)
    now = utc(now or timezone.now())
    source = UsageSource.objects.filter(workspace=workspace).first()
    if source and source.kind == "inbox" and inbox.expired(source, now):
        # Erase on the first worker sweep, even when reading is paused.
        source.payload.envelope = b""
        _record(source, seat, now, "held", inbox.EXPIRED, digest=source.digest)
        return True
    if not source or not source.due or source.due > now:
        return False
    state = watch.read(seat, history_limit=1)
    if not _enabled(source, seat, state["policy"]):
        return False
    try:
        with transaction.atomic():
            _sync(source, seat, state, now, scheduled=True)
    except (ValueError, ArithmeticError, OSError, KeyError):
        source.refresh_from_db()
        source.checked = now
        _retry(source, seat, now)
    return True
