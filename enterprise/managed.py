"""Local OIDC relying party. Pin the issuer, callback, keys, algorithm and test directory."""
from copy import deepcopy
from datetime import timedelta
from http.client import HTTPConnection, HTTPException
import os
import secrets
import time
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import SESSION_KEY, login, logout
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import path, re_path
from django.utils import timezone
from django.views.decorators.http import require_GET
import jwt

from . import issuer, oidc, stage_factors
from .shared import admit, registration_available

BACKEND = "enterprise.managed.SessionOnly"
TARGETS = {"directory": "/directory/", "sessions": "/account/", "close": "/closure/", "delete": "/workspace/close/"}


def configure(config):
    directory, _, origin, callback = issuer.configuration()
    if stage_factors.required():
        config.OIDC_REQUIRE_MFA = True
        config.OIDC_ACR = stage_factors.CLASS
        config.OIDC_NODE_PROVIDER = os.getenv("YAWN_NODE_PROVIDER") == "1"
    config.OIDC_PINS = oidc.public_keys(directory)
    config.OIDC_ISSUER = origin
    config.OIDC_CALLBACK = callback
    config.MANAGED_IDENTITY = True
    config.SESSION_COOKIE_NAME = "yawn_stage"
    config.SESSION_COOKIE_SAMESITE = "Lax"  # Top-level GET from localhost to 127.0.0.1.
    config.AUTHENTICATION_BACKENDS = [BACKEND]
    config.MIDDLEWARE = session_middleware(config.MIDDLEWARE)
    config.SECURE_REFERRER_POLICY = "same-origin"
    config.TEMPLATES = deepcopy(config.TEMPLATES)
    config.TEMPLATES[0]["OPTIONS"]["context_processors"].append("enterprise.managed.context")


class SessionOnly:
    def authenticate(self, request, **kwargs):
        return None

    def get_user(self, user_id):
        from django.contrib.auth.models import User
        user = User.objects.select_related("managedidentity").filter(
            pk=user_id, is_active=True, managedidentity__issuer=settings.OIDC_ISSUER).first()
        if (user and not user.has_usable_password()
                and user.email == user.username == issuer.DIRECTORY.get(user.managedidentity.subject)):
            return user
        return None


def session_middleware(existing):
    items = list(existing)
    items.insert(items.index("django.contrib.auth.middleware.AuthenticationMiddleware") + 1,
                 "enterprise.managed.require_binding")
    return items


def require_binding(get_response):
    """Invalidate changed identities and insufficient assurance before upload or workspace access."""
    def handle(request):
        if SESSION_KEY in request.session:
            binding = request.session.get("identity", {})
            user = request.user
            if (not user.is_authenticated or binding.get("issuer") != settings.OIDC_ISSUER
                    or binding.get("subject") != user.managedidentity.subject
                    or (getattr(settings, "OIDC_ACR", None) and binding.get("acr") != settings.OIDC_ACR)
                    or (getattr(settings, "OIDC_REQUIRE_MFA", False) and binding.get("mfa") is not True)):
                logout(request)
        return get_response(request)
    return handle


def context(request):
    proof = request.session.get("proof", {})
    fresh = (proof.get("until", 0) > time.time()
             and proof.get("workspace") == request.session.get("workspace")
             and proof.get("seat") == request.session.get("workspace_seat"))
    return {"managed": True, "two_steps": bool(getattr(settings, "OIDC_ACR", None)),
            "verified_for": proof.get("intent") if fresh else None}


def confirmed(request, user, intent):
    if not getattr(settings, "MANAGED_IDENTITY", False):
        return user.check_password(request.POST.get("password", ""))
    verified = context(request)["verified_for"]
    request.session.pop("proof", None)
    return verified == intent and user.pk == request.user.pk


@require_GET
def landing(request, intent="login", error=None):
    if request.user.is_authenticated and not error:
        return redirect("/choose/")
    return render(request, "managed.html", {"intent": intent, "error": error, "policy": settings.ENROLLMENT},
                  status=400 if error else 200)


@require_GET
def start(request, intent):
    if intent == "directory" and not getattr(settings, "OIDC_ACR", None):
        raise PermissionDenied
    if intent in TARGETS:
        if not request.user.is_authenticated:
            return redirect("/login/")
    elif intent not in ("login", "signup") or request.user.is_authenticated:
        raise PermissionDenied
    if request.build_absolute_uri("/oidc/callback/") != settings.OIDC_CALLBACK:
        raise PermissionDenied
    if getattr(settings, "SHARED_REHEARSAL", False) and not admit("identity", 1, 40):
        return HttpResponse("Sign-in requests paused. Try again in one minute.", status=429,
                            content_type="text/plain", headers={"Retry-After": "60"})
    if not available():
        return landing(request, intent, error="The identity provider is unavailable. Try again when it returns.")
    flow = dict(intent=intent, state=secrets.token_urlsafe(32), nonce=secrets.token_urlsafe(32),
                verifier=secrets.token_urlsafe(32), started=int(time.time()), until=time.time() + 300,
                user=request.user.pk, seat=request.session.get("workspace_seat"),
                workspace=request.session.get("workspace"))
    request.session.pop("proof", None)
    request.session["oidc"] = flow
    query = dict(
        response_type="code", client_id=issuer.CLIENT, redirect_uri=settings.OIDC_CALLBACK,
        scope="openid email", state=flow["state"], nonce=flow["nonce"], prompt="login", max_age="0",
        code_challenge_method="S256", code_challenge=issuer.challenge(flow["verifier"]))
    if getattr(settings, "OIDC_ACR", None):
        query["acr_values"] = settings.OIDC_ACR
    return redirect(settings.OIDC_ISSUER + "/authorize?" + urlencode(query))


def _transport():
    # Never follow redirects, proxies or hosts from callbacks.
    host = settings.OIDC_ISSUER.removeprefix("http://")
    return HTTPConnection("127.0.0.1", int(host.split(":")[1]), timeout=3), host


def _request(path, form=None):
    connection, host = _transport()
    try:
        headers = {"Host": host}
        if form is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            connection.request("POST", path, urlencode(form), headers)
        else:
            connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        body = response.read(16385)
        mime = ("application/jwk-set+json" if path == oidc.KEYS and getattr(settings, "OIDC_NODE_PROVIDER", False)
                else "application/json")
        if response.status != 200 or len(body) > 16384 or response.headers.get_content_type() != mime:
            raise ValueError
        return oidc.document(body)
    finally:
        connection.close()


def _discover():
    # Metadata confirms configured destinations. No remote value determines a URL.
    info = _request(oidc.DISCOVERY)
    for field, expected in oidc.metadata(settings.OIDC_ISSUER).items():
        if info.get(field) != expected or type(info.get(field)) is not type(expected):
            raise ValueError("Unexpected identity provider metadata")


def available():
    try:
        _discover()
        return True
    except (OSError, HTTPException, ValueError):
        return False


def exchange(code, verifier):
    _discover()
    return _request("/token", dict(
        client_id=issuer.CLIENT, grant_type="authorization_code", code=code,
        redirect_uri=settings.OIDC_CALLBACK, code_verifier=verifier,
    ))["id_token"]


def claims(token, nonce, *, started, require_mfa=False):
    if not isinstance(token, str) or len(token) > 8192:
        raise ValueError
    header = jwt.get_unverified_header(token)
    key = oidc.signing_key(header, _request(oidc.KEYS), settings.OIDC_PINS,
                           node_profile=getattr(settings, "OIDC_NODE_PROVIDER", False))
    data = jwt.decode(token, key, algorithms=["RS256"], issuer=settings.OIDC_ISSUER,
                      audience=issuer.CLIENT, options={"strict_aud": True, "require": [
                          "iss", "sub", "aud", "iat", "exp", "nonce", "email", "email_verified", "amr", "auth_time"]})
    if (data["nonce"] != nonce or data.get("azp", issuer.CLIENT) != issuer.CLIENT
            or type(data["iat"]) is not int or type(data["exp"]) is not int
            or type(data["auth_time"]) is not int or not started <= data["auth_time"] <= data["iat"]
            or not 0 < data["exp"] - data["iat"] <= 300
            or data["email_verified"] is not True or data["email"] != issuer.DIRECTORY[data["sub"]]
            or not isinstance(data["amr"], list) or not data["amr"]
            or not all(isinstance(v, str) and v.strip() for v in data["amr"])
            or (require_mfa and "mfa" not in data["amr"])
            or (getattr(settings, "OIDC_ACR", None) and (
                data.get("acr") != settings.OIDC_ACR or sorted(data["amr"]) != sorted(stage_factors.METHODS)))):
        raise ValueError
    return data


@transaction.atomic
def account(data, intent):
    from django.contrib.auth.models import User
    from .accounts import _pending, _taken
    from .models import ManagedIdentity

    binding = dict(issuer=data["iss"], subject=data["sub"])
    address = data["email"]
    user = User.objects.select_for_update(of=("self",)).filter(managedidentity__issuer=binding["issuer"],
                                                  managedidentity__subject=binding["subject"]).first()
    if user:
        if not user.is_active or user.has_usable_password() or user.username != address or user.email != address:
            raise PermissionDenied
        return user, False
    if (intent != "signup" or settings.ENROLLMENT not in ("open", "invited")
            or not registration_available() or _taken(address)
            or (settings.ENROLLMENT == "invited" and not _pending().select_for_update().filter(email=address).exists())):
        raise PermissionDenied
    user = User.objects.create_user(username=address, email=address)
    ManagedIdentity.objects.create(user=user, **binding)
    return user, True


@require_GET
def callback(request):
    flow = request.session.pop("oidc", None)
    args = request.GET
    if (not flow or flow["until"] <= time.time() or request.user.pk != flow["user"]
            or request.session.get("workspace") != flow["workspace"] or "error" in args
            or request.session.get("workspace_seat") != flow.get("seat")
            or args.getlist("state") != [flow["state"]] or args.getlist("iss") != [settings.OIDC_ISSUER]
            or len(args.getlist("code")) != 1 or not issuer.OPAQUE.fullmatch(args["code"])):
        return landing(request, error="This sign-in request expired or changed. Please start again.")
    intent = flow["intent"]
    try:
        data = claims(exchange(args["code"], flow["verifier"]), flow["nonce"],
                      started=flow["started"], require_mfa=getattr(settings, "OIDC_REQUIRE_MFA", False))
        user, created = account(data, intent)
    except (OSError, HTTPException):
        return landing(request, error="The identity provider is unavailable. Try again when it returns.")
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError,
            jwt.InvalidTokenError, IntegrityError, PermissionDenied):
        return landing(request, error="We couldn’t verify an active account. If you’re new, create a free account.")
    if intent in TARGETS:
        if user.pk != flow["user"]:
            return landing(request, error="Verify with the same address you signed in with.")
        request.session.cycle_key()
        request.session["proof"] = dict(intent=intent, workspace=flow["workspace"],
                                        seat=flow.get("seat"), until=time.time() + 120)
        return redirect(TARGETS[intent])
    if intent == "signup" and not created:
        return landing(request, error="This address already has an account. Sign in to reopen your workspaces.")
    login(request, user, backend=BACKEND)
    request.session["identity"] = dict(issuer=data["iss"], subject=data["sub"], mfa="mfa" in data["amr"],
                                       acr=getattr(settings, "OIDC_ACR", None))
    request.session.set_expiry(timezone.now() + timedelta(seconds=settings.SESSION_COOKIE_AGE))
    return redirect("/choose/")


urlpatterns = [
    path("login/", landing), path("signup/", landing, {"intent": "signup"}),
    path("oidc/start/<str:intent>/", start), path("oidc/callback/", callback),
    re_path(r"^(?:reset|verify|mail|password)/.*$", landing, {"intent": "recovery"}),
]
