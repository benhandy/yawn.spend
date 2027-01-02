"""One-slot, transactional inbox for the fictional staging exporter.

The producer can deliver a complete snapshot, never read it or authorize a
correction. A worker and producer serialize on the same business row. The
sequence high-water mark survives disposal of the short-lived raw object.
"""
from datetime import timedelta
from hashlib import sha256
import re
import secrets

from cryptography.fernet import InvalidToken
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from pilot import store
from . import ops, watch
from .freshness import utc
from .models import Membership, UsageSource
from .publish import LIMIT

TTL = timedelta(hours=48)
WAIT = "Waiting for a complete UTC snapshot in the private inbox."
EXPIRED = "Unread or held snapshot expired. Publish a new sequence. Accepted evidence is unchanged."
QUARANTINE = "Delivery quarantined. Check the import key and retry manually or publish a replacement."


def enabled():
    return getattr(settings, "STAGE_REHEARSAL", False)


def issue(source):
    """The caller has locked the workspace and verified the current owner."""
    token = f"{source.seat_id}.{secrets.token_urlsafe(32)}"
    source.payload.publisher_hash = sha256(token.encode()).hexdigest()
    source.payload.envelope = b""
    source.queued = False
    source.failures = 0
    source.version = secrets.randbits(52) + 1
    return token


def _binding(source):
    return (f"inbox/v1/{source.workspace_id}/{source.identity.hex}/{source.seat_id}/"
            f"{source.sequence}/{utc(source.received).isoformat()}/{source.digest}/").encode()


def expired(source, now):
    return bool(source.payload.envelope and now >= source.received + TTL)


def load(source, now):
    if expired(source, now):
        source.payload.envelope = b""
        raise ValueError(EXPIRED)
    if now < source.received:
        raise ValueError("Check the UTC clock before reprocessing this delivery.")
    try:
        content = settings.IMPORT_CIPHER.decrypt(bytes(source.payload.envelope))
    except InvalidToken:
        raise ValueError(QUARANTINE) from None
    prefix = _binding(source)
    raw = content[len(prefix):]
    if (not content.startswith(prefix) or not 0 < len(raw) <= LIMIT
            or sha256(raw).hexdigest() != source.digest):
        raise ValueError(QUARANTINE)
    return raw, utc(source.received).isoformat()


class Suspended(PermissionDenied):
    """Only for a verified publisher with a paused matching connection."""


def _authorized(token):
    from . import ingest

    match = re.fullmatch(r"([1-9][0-9]{0,18})\.[A-Za-z0-9_-]{43}", token)
    if not enabled() or not match or int(match[1]) >= 2**63:
        raise PermissionDenied
    seat = Membership.objects.filter(pk=match[1], role="owner", user__is_active=True).first()
    if not seat:
        raise PermissionDenied
    workspace = store._workspace(seat, write=True)
    source = UsageSource.objects.filter(workspace=workspace, kind="inbox").first()
    if not source or not secrets.compare_digest(source.payload.publisher_hash, sha256(token.encode()).hexdigest()):
        raise PermissionDenied
    policy = watch.read(seat, history_limit=1)["policy"]
    if source.seat_id != seat.pk or source.scope != ingest._scope(policy):
        raise PermissionDenied
    if not ingest._enabled(source, seat, policy):
        raise Suspended
    return seat, source


@transaction.atomic
def next_sequence(token):
    """Poll the committed high-water mark. Never expose a charge to the exporter."""
    _, source = _authorized(token)
    if (source.queued or source.payload.pending) and not expired(source, utc(timezone.now())):
        return None
    return source.sequence + 1


@transaction.atomic
def publish(token, raw, sequence, *, now=None):
    """Return False for an idempotent retry. Never overwrite unprocessed work."""
    from . import ingest

    if (not isinstance(raw, bytes) or not 0 < len(raw) <= LIMIT or not raw.endswith(b"\n")
            or type(sequence) is not int or not 0 < sequence < 2**53):
        raise ValueError("Use a finished CSV and a positive publication sequence.")
    seat, source = _authorized(token)
    digest = sha256(raw).hexdigest()
    if sequence == source.sequence and digest == source.digest:
        return False
    now = utc(now or timezone.now())
    if sequence <= source.sequence or (source.received and now < source.received):
        raise ValueError("Out-of-order publication.")
    if (source.queued or source.payload.pending) and not expired(source, now):
        raise ValueError("A delivery is still awaiting processing or review.")
    source.sequence, source.digest, source.received = sequence, digest, now
    source.payload.envelope = settings.IMPORT_CIPHER.encrypt(_binding(source) + raw)
    source.queued = True
    source.failures = 0
    source.due = now
    ingest._record(source, seat, now, "waiting", "Delivered. Waiting for financial checks.", digest=digest)
    return True
