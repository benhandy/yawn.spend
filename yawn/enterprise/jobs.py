"""Durable, tenant-scoped intake. Lock the business, never a parser process."""
import json
import os
import tempfile
import time
from datetime import timedelta
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import OperationalError, close_old_connections, transaction
from django.db.models import Case, Q, When
from django.utils import timezone
from django.http import Http404

from pilot import finance, store
from .models import ImportJob, Membership
from . import notifications, duplicates, entitlements, ingest, ops, watch

TTL = timedelta(minutes=15)
LEASE = timedelta(seconds=30)
ATTEMPTS = 2
ACTIVE = ("queued", "running", "ready")
PAUSED = "Imports are paused. Saved reviews are available. Check with the local operator."
FAILED = "We couldn’t process this file. Start a new preview. Saved periods are unchanged."


def _cipher():
    if getattr(settings, "SHARED_REHEARSAL", False):
        return settings.IMPORT_CIPHER
    # Atomic, first-use installation for the disposable cluster. The key must
    # survive app restarts, but must never be copied alongside a database dump.
    path = settings.STATE / "import.key"
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=settings.STATE) as temporary:
            temporary.write(Fernet.generate_key())
            temporary.flush()
            try:
                os.link(temporary.name, path)
            except FileExistsError:
                pass
    return Fernet(path.read_bytes())


def _prefix(job, kind):
    return f"{job.workspace_id}/{job.pk}/{job.generation}/{kind}/".encode()


def _open(job, kind):
    data = _cipher().decrypt(bytes(job.payload))
    prefix = _prefix(job, kind)
    if not data.startswith(prefix):
        raise InvalidToken
    return data[len(prefix):]


def _scoped(member):
    """Called inside atomic. Expire old jobs and invalidate superseded work."""
    workspace = store._workspace(member, write=True)
    rows = ImportJob.objects.filter(workspace=workspace)
    rows.filter(created__lte=timezone.now() - TTL).delete()
    mine = rows.filter(actor_id=member.user_id, seat_id=member.pk)
    rows.exclude(actor_id=member.user_id, seat_id=member.pk).delete()
    mine.filter(state__in=ACTIVE).exclude(generation=workspace.generation).update(
        state="canceled", payload=b"", message="The workspace changed. Preview again.", lease=None)
    return workspace, mine


def _one(rows, pk):
    try:
        return rows.get(pk=UUID(str(pk)))
    except (ValueError, ImportJob.DoesNotExist):
        raise store.Conflict from None


@transaction.atomic
def enqueue(member, generation, raw, extension, *, request_id=None, repair=None, pair=None):
    workspace, rows = _scoped(member)
    if ops.paused():
        raise finance.Hold(PAUSED)
    if generation != workspace.generation:
        raise store.Conflict
    if not raw or extension not in ("csv", "xlsx"):
        raise finance.Hold(finance.FORMAT)
    if len(raw) > finance.MAX_BYTES:
        raise finance.Hold("Choose a file of at most 1,000,000 bytes.")
    # The form's server-generated, session-signed UUID fences double clicks.
    # Never return the preview of a different file submitted from a stale tab.
    parent = choice = None
    if pair:
        boundary, choice = pair
        if (repair or extension != "csv" or choice not in duplicates.CHOICES
                or not 0 < boundary < len(raw)):
            raise finance.Hold("Choose an original CSV and a separate fresh export.")
        raw = boundary.to_bytes(4, "big") + raw
    if repair:
        parent, choice = repair
        case = repeat_case(_one(rows, parent), workspace.generation)
        if not case:
            raise store.Conflict
        choice = duplicates.encode(case, choice)
        parent = UUID(str(parent))
    if request_id:
        existing = rows.filter(pk=request_id).first()
        if existing:
            if (existing.state in ("queued", "running") and existing.extension == extension
                    and (existing.source_job, existing.source_choice) == (parent, choice)):
                try:
                    if _open(existing, "raw") == raw:
                        return existing
                except (OSError, InvalidToken):
                    pass
            raise store.Conflict
    pending = rows.filter(state__in=ACTIVE)
    if pending.count() >= 3:
        raise finance.Hold("Three imports are open. Finish or cancel a preview before uploading.")
    if rows.count() >= 50:
        raise finance.Hold("This workspace reached 50 imports in 15 minutes. Try again later.")
    if limit := entitlements.import_limit(workspace):
        raise finance.Hold(limit)
    if getattr(settings, "SHARED_REHEARSAL", False):
        from .shared import admit
        if not admit("preview", len(raw), entitlements.limit("MB_PER_MINUTE") * 1_000_000):
            raise finance.Hold("The preview service is busy. Retry in one minute. Saved bills are unchanged.")
    job = ImportJob(workspace=workspace, seat_id=member.pk, actor_id=member.user_id,
                    generation=generation, extension=extension)
    if request_id:
        job.pk = UUID(request_id)
    job.source_job, job.source_choice = parent, choice
    job.payload = _cipher().encrypt(_prefix(job, "raw") + raw)
    job.save(force_insert=True)
    ops.audit(member, "import.queued")
    return job


@transaction.atomic
def lookup(member, pk):
    return _one(_scoped(member)[1], pk)


@transaction.atomic
def recent(member):
    active_first = Case(When(state__in=ACTIVE, then=0), default=1)
    workspace, mine = _scoped(member)
    # A repairable hold has a sealed case. Do not load it into the workspace.
    repairable = Case(When(state="held", generation=workspace.generation,
                           source_choice__isnull=True, source_job__isnull=True,
                           then=~Q(payload=b"")), default=False)
    return list(mine.defer("payload").annotate(repairable=repairable)
                .order_by(active_first, "-repairable", "-created")[:10])


def repeat_case(job, generation):
    if job.source_choice == "duration" or job.state != "held" or job.generation != generation or not job.payload:
        return None
    try:
        return json.loads(_open(job, "repeat"))
    except (InvalidToken, OSError):
        raise finance.Hold(FAILED) from None


def retry_case(member, job):
    try:
        parent = lookup(member, job.source_job)
    except store.Conflict:
        return None
    return repeat_case(parent, job.generation)


def _result(job):
    if job.state != "ready":
        raise store.Conflict
    try:
        return json.loads(_open(job, "preview"))
    except (InvalidToken, OSError):
        raise finance.Hold(FAILED) from None


@transaction.atomic
def result(member, pk):
    return _result(lookup(member, pk))


def _finish(job, state, message="", payload=b""):
    job.state, job.message, job.payload, job.lease = state, message, payload, None
    job.save(force_update=True)
    if state in ("held", "failed", "duplicate", "ready"):
        ops.record_job(job, state)


@transaction.atomic
def accept(member, pk):
    job = lookup(member, pk)
    if job.state == "accepted":
        try:
            return store.get(member, job.revision_id)
        except Http404:
            raise store.Conflict from None
    if ops.paused():
        raise finance.Hold(PAUSED)
    data = _result(job)
    revision = store.save(member, job.generation, data)
    if "resolution" in data:
        ops.audit(member, "repeat." + data["resolution"]["choice"])
    job.revision_id = revision.pk
    _finish(job, "accepted")
    return revision


@transaction.atomic
def cancel(member, pk):
    job = lookup(member, pk)
    if job.state not in ACTIVE and job.state != "canceled":
        raise store.Conflict
    _finish(job, "canceled", "Import canceled.")


def purge(workspace):
    """Called inside the same locked transaction as the generation advance."""
    ImportJob.objects.filter(workspace=workspace).delete()


@transaction.atomic
def _claim(member):
    _, rows = _scoped(member)
    now = timezone.now()
    if ops.paused() or rows.filter(state="running", lease__gt=now).exists():
        return None
    job = rows.filter(state__in=("queued", "running")).order_by("created").first()
    if job is None:
        return None
    if job.attempts >= ATTEMPTS:
        _finish(job, "failed", FAILED)
        return None
    job.state, job.lease = "running", now + LEASE
    ops.record_job(job, "retry" if job.attempts else "queue_delay")
    job.attempts += 1
    job.save(update_fields=["state", "lease", "attempts"])
    return job


@transaction.atomic
def _publish(member, claim, data, hold):
    from .periods import Unequal, validate

    job = lookup(member, claim.pk)
    if job.state != "running" or job.attempts != claim.attempts or job.lease <= timezone.now():
        return
    if ops.paused():
        _finish(job, "canceled", PAUSED)
    elif isinstance(hold, duplicates.Repeated) and not job.source_job:
        sealed = _cipher().encrypt(_prefix(job, "repeat") + json.dumps(hold.case).encode())
        _finish(job, "held", str(hold), payload=sealed)
    elif hold:
        _finish(job, "held", str(hold))
    elif data is None:
        if job.attempts < ATTEMPTS:
            _finish(job, "queued", payload=job.payload)
        else:
            _finish(job, "failed", FAILED)
    else:
        try:
            if job.source_job:
                case = retry_case(member, job)
                if not case:
                    raise finance.Hold("Source check expired. Start again with the original export.")
                duplicates.verify(data, case, job.source_choice)
            match = validate(data, store.history(member))
            if match and duplicates.unchanged(match.data, data):
                job.revision_id = match.pk
                _finish(job, "duplicate")
                return
        except finance.Hold as error:
            if not job.source_job and isinstance(error, Unequal):
                job.source_choice = "duration"
                sealed = _cipher().encrypt(_prefix(job, "duration") + json.dumps(data).encode())
                _finish(job, "held", str(error), payload=sealed)
                return
            _finish(job, "held", str(error))
            return
        sealed = _cipher().encrypt(_prefix(job, "preview") + json.dumps(data).encode())
        _finish(job, "ready", payload=sealed)


def _parse(claim):
    from .parser import parse
    raw = _open(claim, "raw")
    if claim.source_job or not claim.source_choice:
        return parse(raw, claim.extension)
    # A preflight pair is one encrypted job, with each CSV independently
    # re-parsed in an isolated child. Never trust a browser projection.
    split = 4 + int.from_bytes(raw[:4], "big")
    if claim.source_choice not in duplicates.CHOICES or not 4 < split < len(raw):
        raise finance.Hold(duplicates.MISMATCH)
    try:
        parse(raw[4:split], "csv")
    except duplicates.Repeated as original:
        case = original.case
    else:
        raise finance.Hold("The original export does not identify a repeated charge.")
    if "groups" in case:
        raise finance.Hold("Preview the original export first to check each group separately.")
    try:
        data = parse(raw[split:], "csv")
    except duplicates.Repeated:
        raise finance.Hold("The fresh export still has repeated charges. Check the ledger again.") from None
    duplicates.verify(data, case, claim.source_choice)
    return data


def work_once(*, budgets=True):
    # Only read the membership directory without a scope. The worker cannot
    # read any payload before rechecking the owner inside the transaction.
    worked = False
    for member in Membership.objects.filter(role="owner", user__is_active=True).order_by("pk"):
        try:
            if budgets and ingest.tick(member):
                worked = True
            if budgets and watch.tick(member):
                worked = True
            if budgets and notifications.tick(member):
                worked = True
            claim = _claim(member)
            if not claim:
                continue
            worked = True
            data, hold = None, ""
            try:
                data = _parse(claim)
            except finance.Hold as error:
                hold = error
            except (InvalidToken, OSError, RuntimeError):
                pass  # Transient process failure. Never log input or parser errors.
            _publish(member, claim, data, hold)
        except (PermissionDenied, store.Conflict):
            continue  # Removed owner or deleted work.
    return worked


def run(*, on_poll=None):
    # Budget intervals start at one minute. Avoid doubling database traffic
    # on every half-second import poll or when draining an import backlog.
    next_scan = 0
    while True:
        try:
            scan = time.monotonic() >= next_scan
            worked = work_once(budgets=scan)
            if scan:
                next_scan = time.monotonic() + 5
            if on_poll:
                on_poll()
            if not worked:
                time.sleep(0.5)
        except OperationalError:
            close_old_connections()
            time.sleep(2)
