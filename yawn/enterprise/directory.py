"""Restricted SCIM Users adapter. Explicitly enabled only in the fresh stage check."""
from datetime import timedelta
import re
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core import signing
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import render, redirect
from django.urls import path
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from pilot import store
from pilot.views import _issue, _owner, _read
from . import governance, issuer, managed, oidc, ops, stage_factors
from .models import Audit, DirectoryWatermark, Membership

PURPOSE = "stage.scim.reviewer"
USER = governance.USER_SCHEMA
PATCH = "urn:ietf:params:scim:api:messages:2.0:PatchOp"
ERROR = "urn:ietf:params:scim:api:messages:2.0:Error"
MIME = "application/scim+json"
EVENTS = ("directory.delegated", "directory.revoked", "ownership.transferred")
MAX_AGE = 300


def _enabled():
    if not (getattr(settings, "STAGE_REHEARSAL", False) and getattr(settings, "OIDC_REQUIRE_MFA", False)
            and getattr(settings, "OIDC_ACR", None) == stage_factors.CLASS):
        raise Http404


def _last(owner):
    return Audit.objects.filter(workspace_id=owner.workspace_id, action__in=EVENTS).order_by("-pk").first()


def _binding(user):
    identity = user.managedidentity
    if (not user.is_active or user.has_usable_password() or identity.issuer != settings.OIDC_ISSUER
            or issuer.DIRECTORY.get(identity.subject) != user.username or user.email != user.username):
        raise PermissionDenied
    return identity.subject


def _scoped(owner, subject, event):
    """Recheck owner and managed subject on every call. No session or password hash in the credential."""
    session_binding = salted_hmac(PURPOSE, owner.user.get_session_auth_hash(), algorithm="sha256").hexdigest()
    return [settings.OIDC_ISSUER, owner.workspace_id, owner.pk, owner.user_id, _binding(owner.user),
            subject.pk, _binding(subject), event.pk, session_binding]


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def directory(request):
    _enabled()
    owner = _owner(request)
    workspace = store._workspace(owner, write=True)
    current = _last(owner)
    revision = [owner.pk, current.pk if current else None]
    active = current and current.action == EVENTS[0] and current.created + timedelta(seconds=MAX_AGE)
    if request.method == "POST":
        try:
            if (_read(request, owner, PURPOSE)[1] != revision
                    or any(len(v) != 1 for _, v in request.POST.lists())):
                raise PermissionDenied
        except store.Conflict:
            raise PermissionDenied from None
        if request.POST.get("action") == "stop":
            ops.audit(owner, EVENTS[1])
            return redirect("/directory/")
        subject_id = request.POST.get("subject")
        if (request.POST.get("action") != "authorize" or request.POST.get("confirm") != "yes"
                or subject_id not in issuer.DIRECTORY or subject_id == _binding(owner.user)
                or not managed.confirmed(request, owner.user, "directory")):
            raise PermissionDenied
        subject = User.objects.filter(is_active=True, managedidentity__issuer=settings.OIDC_ISSUER,
                                      managedidentity__subject=subject_id).first()
        if not subject:
            return render(request, "directory.html", {"missing": True, "business": workspace.name}, status=422)
        ops.audit(owner, EVENTS[0])
        payload = _scoped(owner, subject, _last(owner))
        encoded = urlsafe_base64_encode(signing.dumps(payload, salt=PURPOSE).encode())
        watermark = DirectoryWatermark.objects.filter(workspace=workspace, user=subject).first()
        return JsonResponse(dict(credential=encoded, expires_in=MAX_AGE,
                                 resource=str(watermark.external) if watermark else None),
                            headers={"Content-Disposition": 'attachment; filename="temporary-directory.json"'})
    return render(request, "directory.html", dict(
        owner=True, business=workspace.name, seat=owner.pk,
        expires=active if active and active > timezone.now() else None,
        subjects=[(k, v) for k, v in issuer.DIRECTORY.items() if k != _binding(owner.user)],
        token=_issue(request, owner, PURPOSE, revision)))


def _error(status, detail):
    return JsonResponse(dict(schemas=[ERROR], status=str(status), detail=detail), status=status, content_type=MIME)


def _etag(cursor):
    return f'W/"{cursor.revision}"'


def _result(request, subject, cursor, status):
    resource = str(cursor.external)
    location = request.build_absolute_uri("/scim/v2/Users/" + resource)
    response = JsonResponse(dict(
        schemas=[USER], id=resource, userName=subject.username,
        externalId=subject.managedidentity.subject, active=cursor.active,
        meta=dict(resourceType="User", version=_etag(cursor), location=location),
    ), status=status, content_type=MIME)
    response["ETag"] = _etag(cursor)
    response["Location"] = location
    return response


@transaction.atomic
def _apply(request, resource, payload, data):
    # Same user -> workspace lock order as closure and transfer.
    subject = User.objects.select_for_update(no_key=True).get(pk=payload[5])
    owner = Membership.objects.get(pk=payload[2], workspace_id=payload[1], role="owner")
    workspace = store._workspace(owner, write=True)
    event = _last(owner)
    if (not event or event.action != EVENTS[0] or payload != _scoped(owner, subject, event)
            or event.created + timedelta(seconds=MAX_AGE) <= timezone.now()):
        raise PermissionDenied
    cursor = DirectoryWatermark.objects.filter(workspace=workspace, user=subject).first()
    if resource is None:
        if request.method != "POST":
            return _error(405, "Create a User with POST.")
        if (set(data) != {"schemas", "externalId", "userName", "active"}
                or data["schemas"] != [USER] or data["externalId"] != subject.managedidentity.subject
                or data["userName"] != subject.username or type(data["active"]) is not bool):
            raise ValueError
        if cursor:
            return _error(409, "Already registered. Retrieve the resource before updating.")
        active, key, revision = data["active"], uuid4(), 1
    else:
        if not cursor or cursor.external != resource:
            return _error(404, "Unknown resource.")
        if request.method == "GET":
            if cursor.active and not Membership.objects.filter(workspace=workspace, directory_id=resource,
                                                                user=subject, role="reviewer").exists():
                result = _error(409, "Seat suspended locally. Set active to false before reauthorizing.")
                result["ETag"] = _etag(cursor)
                return result
            return _result(request, subject, cursor, 200)
        if request.method != "PATCH":
            return _error(405, "Use GET or PATCH.")
        if request.headers.get("If-Match") != _etag(cursor):
            return _error(412, "Review the current version before updating.")
        changes = data.get("Operations")
        if (set(data) != {"schemas", "Operations"} or data["schemas"] != [PATCH]
                or not isinstance(changes, list) or len(changes) != 1 or not isinstance(changes[0], dict)
                or type(changes[0].get("value")) is not bool
                or changes[0] != dict(op="replace", path="active", value=changes[0]["value"])):
            raise ValueError
        active = changes[0]["value"]
        key, revision = resource, cursor.revision + int(active != cursor.active)
    governance.sync_reviewer(owner, subject, dict(schemas=[USER], id=str(key), userName=subject.username,
                                                 active=active), revision=revision)
    cursor = DirectoryWatermark.objects.get(workspace=workspace, external=key)
    return _result(request, subject, cursor, 201 if resource is None else 200)


@csrf_exempt  # Back channel only. Reject all ambient browser credentials and cross-origin requests.
def users(request, resource=None):
    _enabled()
    bearer = re.fullmatch(r"Bearer ([A-Za-z0-9_-]{20,1024})", request.headers.get("Authorization", ""))
    if (not bearer or request.META.get("REMOTE_ADDR") != "127.0.0.1"
            or request.headers.get("Cookie") or "Origin" in request.headers or "Referer" in request.headers
            or request.GET or request.build_absolute_uri("/oidc/callback/") != settings.OIDC_CALLBACK):
        return _error(401, "Isolated directory credential required.")
    try:
        payload = signing.loads(urlsafe_base64_decode(bearer[1]).decode(), salt=PURPOSE, max_age=MAX_AGE)
    except (signing.BadSignature, ValueError):
        return _error(401, "Invalid or expired directory credential.")
    try:
        if int(request.META.get("CONTENT_LENGTH") or 0) > 4096:
            return _error(413, "One User at a time.")
        if request.method in ("POST", "PATCH"):
            if request.content_type != MIME:
                return _error(415, "Use application/scim+json.")
            data = oidc.document(request.body)
        else:
            data = {}
        return _apply(request, resource, payload, data)
    except (ObjectDoesNotExist, PermissionDenied):
        return _error(403, "Permission changed or unavailable.")
    except store.Conflict:
        return _error(409, "Reconcile a manual access change first.")
    except ValueError:
        return _error(400, "Expected one mapped User or one active replacement.")


urlpatterns = [
    path("directory/", directory),
    path("scim/v2/Users", users),
    path("scim/v2/Users/<uuid:resource>", users),
]
