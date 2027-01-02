"""Disposable OpenID Connect code-flow fixture. No real accounts or external network calls."""
import argparse
import base64
import hashlib
import logging
import os
from pathlib import Path
import re
import secrets
from threading import Lock
import time
from urllib.parse import urlencode

from cryptography.hazmat.primitives import serialization as pem
from cryptography.hazmat.primitives.asymmetric import rsa
from django.conf import settings
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
import jwt

from . import oidc, stage_factors

ROOT = Path(__file__).resolve().parent.parent
CLIENT = "yawn-stage-test"
DIRECTORY = {"person-001": "owner@orbit.test", "person-002": "reviewer@orbit.test",
             "person-003": "owner@other.test", "person-004": "new@studio.test"}
OPAQUE = re.compile(r"[a-zA-Z0-9_-]{43}")


def configuration():
    directory = Path(os.environ["YAWN_ISSUER_DIR"])
    port = int(os.getenv("YAWN_ISSUER_PORT", "8773"))
    web = int(os.getenv("YAWN_WEB_PORT", "8771"))
    if (os.getenv("YAWN_RUNTIME") != "stage-test" or os.getenv("YAWN_ENV", "local") != "local"
            or not directory.is_absolute() or directory.is_symlink()
            or not 1024 <= port <= 65535 or not 1024 <= web <= 65535 or port == web):
        raise ValueError("Invalid loopback identity configuration")
    if directory.exists() and (directory.stat().st_mode & 0o077 or directory.stat().st_uid != os.getuid()):
        raise ValueError("Use a private identity directory")
    return directory, port, f"http://localhost:{port}", f"http://127.0.0.1:{web}/oidc/callback/"


def prepare(directory):
    directory.mkdir(mode=0o700, exist_ok=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    for name, value in (
        ("private.pem", key.private_bytes(pem.Encoding.PEM, pem.PrivateFormat.PKCS8, pem.NoEncryption())),
        ("public.pem", key.public_key().public_bytes(pem.Encoding.PEM, pem.PublicFormat.SubjectPublicKeyInfo)),
    ):
        with os.fdopen(os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
            file.write(value)


def challenge(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode()


class Tickets:
    """Short-lived, bounded, one-use handles. Restarting the issuer discards every handle."""
    def __init__(self):
        self.entries = {}
        self.lock = Lock()

    def issue(self, kind, data, ttl=180):
        with self.lock:
            now = time.monotonic()
            self.entries = {k: v for k, v in self.entries.items() if v[0] > now}
            if len(self.entries) >= 512:
                return None
            key = secrets.token_urlsafe(32)
            self.entries[key] = (now + ttl, kind, data)
            return key

    def take(self, key, kind):
        with self.lock:
            expires, expected, data = self.entries.pop(key, (0, None, None))
            if expected == kind and expires > time.monotonic():
                return data


tickets = Tickets()


def page(request, ticket=None, address=None):
    return render(request, "issuer.html", {
        "ticket": ticket, "address": address, "directory": DIRECTORY,
        "factors": bool(getattr(settings, "LOCAL_FACTORS", None)),
        "start": settings.CALLBACK.removesuffix("oidc/callback/") + "login/",
    }, status=200 if ticket else 400)


@require_GET
def authorize(request):
    args = request.GET
    required = dict(client_id=CLIENT, redirect_uri=settings.CALLBACK, response_type="code",
                    scope="openid email", code_challenge_method="S256", prompt="login", max_age="0")
    if getattr(settings, "LOCAL_FACTORS", None):
        required["acr_values"] = stage_factors.CLASS
    if (any(args.getlist(k) != [v] for k, v in required.items())
            or any(len(args.getlist(k)) != 1 or not OPAQUE.fullmatch(args[k])
                   for k in ("state", "nonce", "code_challenge"))):
        return page(request)
    return page(request, tickets.issue("choice", args.dict()))


@require_POST
def choose(request):
    data = tickets.take(request.POST.get("ticket"), "choice")
    subject = request.POST.get("subject")
    if not data or subject not in DIRECTORY:
        return page(request)
    return page(request, tickets.issue("verify", dict(data, sub=subject)), DIRECTORY[subject])


@require_POST
def verify(request):
    data = tickets.take(request.POST.get("ticket"), "verify")
    factors = getattr(settings, "LOCAL_FACTORS", None)
    if factors and data:
        if not factors.accept(data["sub"], request.POST):
            return page(request)
        data["acr"] = stage_factors.CLASS
    if not data or not (code := tickets.issue("code", data | {"auth_time": int(time.time())}, ttl=60)):
        return page(request)
    return redirect(settings.CALLBACK + "?" + urlencode(dict(code=code, state=data["state"], iss=settings.ISSUER)))


@csrf_exempt  # Back channel only. No ambient credentials, no CORS, PKCE required.
@require_POST
def token(request):
    args = request.POST
    required = dict(client_id=CLIENT, grant_type="authorization_code", redirect_uri=settings.CALLBACK)
    if (request.content_type != "application/x-www-form-urlencoded" or "Origin" in request.headers
            or any(args.getlist(k) != [v] for k, v in required.items())
            or any(len(args.getlist(k)) != 1 or not OPAQUE.fullmatch(args[k])
                   for k in ("code", "code_verifier"))):
        return JsonResponse({"error": "invalid_request"}, status=400)
    data = tickets.take(args["code"], "code")
    if not data or not secrets.compare_digest(challenge(args["code_verifier"]), data["code_challenge"]):
        return JsonResponse({"error": "invalid_grant"}, status=400)
    now = int(time.time())
    claims = dict(iss=settings.ISSUER, sub=data["sub"], aud=CLIENT, nonce=data["nonce"], iat=now,
                  exp=now + 120, auth_time=data["auth_time"], email=DIRECTORY[data["sub"]],
                  email_verified=True, amr=["test"])
    if getattr(settings, "LOCAL_FACTORS", None):
        if data.get("acr") != stage_factors.CLASS:
            return JsonResponse({"error": "invalid_grant"}, status=400)
        claims.update(amr=stage_factors.METHODS, acr=stage_factors.CLASS)
    header = {"kid": oidc.key_id(settings.SIGNING_KEY.public_key())}
    signed = jwt.encode(claims, settings.SIGNING_KEY, algorithm="RS256", headers=header)
    return JsonResponse(dict(id_token=signed, token_type="Bearer",
                             access_token=secrets.token_urlsafe(32), expires_in=120))


@require_GET
def discovery(request):
    return JsonResponse(oidc.metadata(settings.ISSUER))


@require_GET
def jwks(request):
    return JsonResponse({"keys": [oidc.jwk(key) for key in settings.PUBLIC_KEYS.values()]})


def boundary(get_response):
    def dispatch(request):
        if (request.META.get("REMOTE_ADDR") != "127.0.0.1"
                or request.get_host() != settings.ISSUER.removeprefix("http://")):
            return HttpResponse(status=400)
        response = get_response(request)
        response["Cache-Control"] = "no-store"
        response["Referrer-Policy"] = "same-origin"
        response["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'none'; object-src 'none'; base-uri 'none'; "
            f"frame-ancestors 'none'; form-action 'self' {settings.CALLBACK}"
        )
        return response
    return dispatch


def asset(request, file):
    return FileResponse((ROOT / file).open("rb"))


urlpatterns = [
    path(oidc.DISCOVERY[1:], discovery), path(oidc.KEYS[1:], jwks),
    path("health/", lambda request: HttpResponse("ready")),
    path("authorize", authorize), path("choose", choose), path("verify", verify), path("token", token),
    path("pilot.css", asset, {"file": "pilot/pilot.css"}),
    path("inter.woff2", asset, {"file": "web/inter.woff2"}),
    path("mark.svg", asset, {"file": "web/mark.svg"}),
]


def main():
    from django.core.wsgi import get_wsgi_application
    from waitress import serve

    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("prepare", "serve"))
    directory, port, issuer, callback = configuration()
    if cli.parse_args().action == "prepare":
        prepare(directory)
        return
    key = pem.load_pem_private_key((directory / "private.pem").read_bytes(), password=None)
    pins = oidc.public_keys(directory)
    if key.public_key() != next(iter(pins.values())):
        raise ValueError("Issuer keys do not match")
    strict = stage_factors.required()
    if strict and os.environ.get("YAWN_NODE_PROVIDER") == "1":
        os.execvp("node", ["node", "evaluation/identity/provider.mjs"])
    factors = stage_factors.Challenges(DIRECTORY, directory / "prover.json") if strict else None
    settings.configure(
        LOCAL_FACTORS=factors,
        SECRET_KEY=secrets.token_urlsafe(64), SIGNING_KEY=key, PUBLIC_KEYS=pins, ISSUER=issuer, CALLBACK=callback,
        ALLOWED_HOSTS=["localhost"], ROOT_URLCONF=__name__, CSRF_COOKIE_NAME="yawn_issuer_csrf",
        CSRF_COOKIE_HTTPONLY=True, DATA_UPLOAD_MAX_MEMORY_SIZE=4096, DATA_UPLOAD_MAX_NUMBER_FIELDS=16,
        TEMPLATES=[dict(BACKEND="django.template.backends.django.DjangoTemplates",
                        DIRS=[ROOT / "enterprise/templates"])],
        MIDDLEWARE=[__name__ + ".boundary", "django.middleware.csrf.CsrfViewMiddleware",
                    "django.middleware.security.SecurityMiddleware"],
    )
    logging.disable(logging.CRITICAL)  # Never log requests, codes or assertions.
    serve(get_wsgi_application(), host="127.0.0.1", port=port, threads=3, connection_limit=24,
          channel_timeout=15, max_request_header_size=8192, max_request_body_size=4097, ident="")


if __name__ == "__main__":
    main()
