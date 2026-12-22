"""Internal contracts. No HTTP endpoints, provider clients or task queues."""
from dataclasses import dataclass
from typing import Protocol

from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.db import transaction

from pilot import store
from .models import Membership


class ManagedIdentity(Protocol):
    """Trusted adapter must verify protocol, issuer, audience, expiry and MFA.

    Resolve the verified issuer/subject pair using a provisioned directory.
    Never resolve a user by email alone. No local password fallback.
    """
    def verified_user_id(self, callback, *, require_mfa: bool) -> int: ...


def managed_member(provider: ManagedIdentity, callback, business: int):
    actor = provider.verified_user_id(callback, require_mfa=True)
    try:
        return Membership.objects.select_related("user", "workspace").get(
            user_id=actor, user__is_active=True, workspace_id=business,
            role__in=("owner", "reviewer"))
    except Membership.DoesNotExist:
        raise PermissionDenied from None


@dataclass(frozen=True)
class ReviewTask:
    """No bill in the queue. Only an internal producer may create this reference."""
    actor: int
    membership: int
    business: int
    generation: int
    revisions: tuple[int, ...]

    @transaction.atomic
    def run(self):
        from pilot.finance import review
        from .models import Workspace

        business = Workspace.objects.select_for_update().get(pk=self.business)
        try:
            seat = Membership.objects.get(pk=self.membership, workspace=business,
                                          user_id=self.actor, user__is_active=True)
        except Membership.DoesNotExist:
            raise PermissionDenied from None
        rows = sorted(store.history(seat), key=lambda row: row.start)
        if (business.generation != self.generation or not rows
                or tuple(row.pk for row in rows) != self.revisions):
            raise store.Conflict
        return review(*(row.data for row in rows))


def hosted_options(env):
    """Validate a future deployment profile without enabling a hosted launcher."""
    keys = ("SPEND_HOST", "SPEND_SECRET", "PGHOST", "PGDATABASE", "PGUSER",
            "PGPASSWORD", "PGSSLROOTCERT")
    if any(not env.get(key, "").strip() for key in keys):
        raise ImproperlyConfigured("Incomplete hosted profile")
    host = env["SPEND_HOST"]
    if ("*" in host or host.startswith(".") or "/" in host or len(env["SPEND_SECRET"]) < 50
            or env["PGHOST"].startswith("/") or env["PGUSER"] in ("workspace", "postgres")):
        raise ImproperlyConfigured("Invalid hosted profile")
    return dict(
        DEBUG=False, SECRET_KEY=env["SPEND_SECRET"], ALLOWED_HOSTS=[host],
        SECURE_SSL_REDIRECT=True, SECURE_HSTS_SECONDS=3600,
        SESSION_COOKIE_SECURE=True, CSRF_COOKIE_SECURE=True,
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_NAME="__Host-spend", SESSION_COOKIE_DOMAIN=None,
        SESSION_COOKIE_AGE=3600, CSRF_USE_SESSIONS=True,
        AUTHENTICATION_BACKENDS=[], EMAIL_BACKEND="django.core.mail.backends.dummy.EmailBackend",
        DATABASES={"default": {
            "ENGINE": "django.db.backends.postgresql", "NAME": env["PGDATABASE"],
            "HOST": env["PGHOST"], "USER": env["PGUSER"], "PASSWORD": env["PGPASSWORD"],
            "OPTIONS": {"sslmode": "verify-full", "sslrootcert": env["PGSSLROOTCERT"]},
        }},
    )
