"""Managed registration, callback and account lifecycle tests. No external services."""
import json
import secrets
import time
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit

from cryptography.hazmat.primitives.asymmetric import rsa
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.test import Client, RequestFactory, TestCase, override_settings
from django.utils import timezone
import jwt

from . import issuer, managed, oidc, stage_factors, urls
from .models import ManagedIdentity

urlpatterns = managed.urlpatterns + urls.urlpatterns
ORIGIN = "http://localhost:8773"
CALLBACK = "http://testserver/oidc/callback/"
ADDRESS = "owner@orbit.test"


@override_settings(ROOT_URLCONF=__name__, ENROLLMENT="open", MANAGED_IDENTITY=True,
                   MIDDLEWARE=managed.session_middleware(settings.MIDDLEWARE),
                   AUTHENTICATION_BACKENDS=[managed.BACKEND], OIDC_ISSUER=ORIGIN,
                   OIDC_CALLBACK=CALLBACK, ISSUER=ORIGIN, CALLBACK=CALLBACK)
class Managed(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.kid = oidc.key_id(self.key.public_key())
        pins = {self.kid: self.key.public_key()}
        keys = self.settings(OIDC_PINS=pins, PUBLIC_KEYS=pins, SIGNING_KEY=self.key)
        keys.enable()
        self.addCleanup(keys.disable)
        self.enterContext(patch.object(managed, "_request", side_effect=self.document))

    def document(self, path):
        self.assertEqual(path, oidc.KEYS)
        return json.loads(issuer.jwks(RequestFactory().get(path)).content)

    def begin(self, intent="signup"):
        with patch.object(managed, "available", return_value=True):
            response = self.client.get(f"/oidc/start/{intent}/")
        query = parse_qs(urlsplit(response.url).query)
        self.assertEqual(query["max_age"], ["0"])
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(query["code_challenge"], [issuer.challenge(self.client.session["oidc"]["verifier"])])
        now = int(time.time())
        self.data = dict(iss=ORIGIN, aud=issuer.CLIENT, sub="person-001", nonce=query["nonce"][0],
                         email=ADDRESS, email_verified=True, amr=["test"], iat=now, auth_time=now, exp=now + 90)
        self.params = dict(iss=ORIGIN, state=query["state"][0], code=secrets.token_urlsafe(32))

    def complete(self, **changes):
        signed = jwt.encode(self.data | changes, self.key, algorithm="RS256", headers={"kid": self.kid})
        with patch.object(managed, "exchange", return_value=signed):
            return self.client.get("/oidc/callback/", self.params)

    def test_registration_duplicate_password_fallback_and_session_expiry(self):
        self.begin()
        self.assertEqual(self.complete().url, "/choose/")
        self.assertFalse(ManagedIdentity.objects.get().user.has_usable_password())
        self.assertEqual(self.complete().status_code, 400)
        Session.objects.update(expire_date=timezone.now())
        self.assertEqual(self.client.get("/choose/").status_code, 302)
        self.begin()
        self.assertContains(self.complete(), "already has an account", status_code=400)
        self.assertEqual(User.objects.count(), 1)
        for path in ("login/", "reset/", "reset/MQ/token/", "password/", "verify/token/", "signup/"):
            self.assertEqual(self.client.post("/" + path, {"email": ADDRESS}).status_code, 405)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_identity_rejection_and_provider_interruption(self):
        for changes in (dict(iss="https://other.test"), dict(aud="another-app"), dict(exp=1),
                        dict(sub="person-003"), dict(nonce="other"), dict(email="unknown@other.test"),
                        dict(email_verified=False), dict(email_verified="true"), dict(email="user@example.com")):
            self.begin()
            self.assertEqual(self.complete(**changes).status_code, 400)
        self.begin()
        with self.settings(OIDC_REQUIRE_MFA=True):
            self.assertEqual(self.complete().status_code, 400)
        self.begin()
        with patch.object(managed, "exchange", side_effect=TimeoutError):
            self.assertContains(self.client.get("/oidc/callback/", self.params), "unavailable", status_code=400)
        self.assertEqual(self.complete().status_code, 400)
        self.begin()
        self.params["state"] = "different"
        self.assertEqual(self.complete().status_code, 400)
        self.assertFalse(User.objects.exists())

    def test_interrupted_start_and_shared_admission(self):
        with patch.object(managed, "available", return_value=False):
            self.assertContains(self.client.get("/oidc/start/login/"), "unavailable", status_code=400)
        with self.settings(SHARED_REHEARSAL=True), patch.object(managed, "admit", return_value=False):
            self.assertEqual(self.client.get("/oidc/start/login/").status_code, 429)
        self.assertNotIn("oidc", self.client.session)

    def test_no_implicit_linking_or_policy_bypass(self):
        for policy in ("closed", "invited"):
            with self.settings(ENROLLMENT=policy):
                self.begin()
                self.assertEqual(self.complete().status_code, 400)
        User.objects.create_user(ADDRESS, ADDRESS, secrets.token_urlsafe())
        self.begin()
        self.assertEqual(self.complete().status_code, 400)
        self.assertFalse(ManagedIdentity.objects.exists())

    def test_reauthentication_is_scoped_and_closed_identity_cannot_return(self):
        self.begin()
        self.complete()
        original, self.client = self.client, Client()
        self.begin("login")
        self.assertEqual(self.complete().url, "/choose/")
        self.assertEqual(self.client.get("/choose/").status_code, 200)
        self.begin("sessions")
        pending = self.data, self.params
        other, self.client = self.client, original
        self.assertEqual(self.client.post("/closure/", {"confirm": "yes"}).status_code, 422)
        self.begin("sessions")
        self.assertEqual(self.complete().url, "/account/")
        self.assertEqual(self.client.post("/account/", {"action": "revoke"}).status_code, 302)
        self.data, self.params = pending
        with patch.object(self, "client", other):
            self.assertEqual(self.complete().status_code, 400)
        self.assertEqual(other.get("/choose/").status_code, 302)
        self.assertEqual(self.client.post("/account/", {"action": "revoke"}).status_code, 422)
        self.begin("close")
        self.assertEqual(self.complete().url, "/closure/")
        self.assertEqual(self.client.post("/closure/", {"confirm": "yes"}).url, "/login/")
        self.begin("login")
        self.assertEqual(self.complete().status_code, 400)
        self.begin("signup")
        self.assertEqual(self.complete().status_code, 400)

    def test_fresh_mfa_and_policy_changes_apply_to_open_sessions(self):
        self.begin()
        self.assertEqual(self.complete().url, "/choose/")
        with self.settings(OIDC_REQUIRE_MFA=True):
            self.assertEqual(self.client.get("/choose/").status_code, 302)
            self.assertNotIn("_auth_user_id", self.client.session)
            for change in ({"amr": ["test"]}, {"amr": "mfa"}, {"amr": ["mfa", None]},
                           {"auth_time": 1}, {"auth_time": True}, {"auth_time": int(time.time()) + 100}):
                self.begin("login")
                self.assertEqual(self.complete(**({"amr": ["mfa"]} | change)).status_code, 400)
            self.begin("login")
            self.assertEqual(self.complete(amr=["mfa"]).url, "/choose/")
            self.assertEqual(self.client.get("/choose/").status_code, 200)
            self.begin("sessions")
            self.assertEqual(self.complete(amr=["test"]).status_code, 400)
            self.assertNotIn("proof", self.client.session)

    def test_subject_reassignment_cannot_reuse_an_address_or_session(self):
        self.begin()
        self.assertEqual(self.complete().url, "/choose/")
        with patch.dict(issuer.DIRECTORY, {"replacement": ADDRESS}):
            ManagedIdentity.objects.update(subject="replacement")
            self.assertEqual(self.client.get("/choose/").status_code, 302)
            self.assertNotIn("_auth_user_id", self.client.session)
        ManagedIdentity.objects.update(subject="person-001")
        self.assertEqual(self.client.get("/choose/").status_code, 302)
        with patch.dict(issuer.DIRECTORY, {"replacement": ADDRESS}):
            for intent in ("login", "signup"):
                self.begin(intent)
                self.assertEqual(self.complete(sub="replacement").status_code, 400)
        self.assertEqual(ManagedIdentity.objects.get().subject, "person-001")

    def test_expired_verification_wrong_verifier_and_code_replay(self):
        factory = RequestFactory()
        ticket = issuer.tickets.issue("verify", {"sub": "person-001"}, ttl=-1)
        self.assertEqual(issuer.verify(factory.post("/verify", {"ticket": ticket})).status_code, 400)
        verifier = secrets.token_urlsafe(32)
        data = dict(sub="person-001", code_challenge=issuer.challenge(verifier), nonce="bound",
                    auth_time=int(time.time()))

        def exchange(code, proof):
            request = factory.post("/token", urlencode(dict(code=code, client_id=issuer.CLIENT,
                                   grant_type="authorization_code", redirect_uri=CALLBACK, code_verifier=proof)),
                                   content_type="application/x-www-form-urlencoded")
            return issuer.token(request)

        code = issuer.tickets.issue("code", data)
        self.assertEqual(exchange(code, secrets.token_urlsafe(32)).status_code, 400)
        self.assertEqual(exchange(code, verifier).status_code, 400)
        code = issuer.tickets.issue("code", data)
        token = json.loads(exchange(code, verifier).content)["id_token"]
        self.assertEqual(managed.claims(token, "bound", started=data["auth_time"])["email"], ADDRESS)
        self.assertEqual(exchange(code, verifier).status_code, 400)

    @override_settings(OIDC_REQUIRE_MFA=True, OIDC_ACR=stage_factors.CLASS)
    def test_dual_proof(self):
        for data in (dict(amr=stage_factors.METHODS), dict(amr=["mfa"], acr=stage_factors.CLASS),
                     dict(amr=["otp", "otp", "mfa"], acr=stage_factors.CLASS)):
            self.begin()
            self.assertEqual(self.complete(**data).status_code, 400)
        self.begin()
        self.assertEqual(self.complete(amr=stage_factors.METHODS, acr=stage_factors.CLASS).url, "/choose/")
        self.assertEqual(self.client.get("/choose/").status_code, 200)
        with self.settings(OIDC_ACR="changed"):
            self.assertEqual(self.client.get("/choose/").status_code, 302)

    def test_session_operations_require_the_same_seat_as_the_idp_challenge(self):
        self.begin()
        self.assertEqual(self.complete().url, "/choose/")
        def switch(seat):
            session = self.client.session
            session["workspace"], session["workspace_seat"] = 42, seat
            session.save()
        switch(18)
        self.begin("sessions")
        switch(21)
        self.assertEqual(self.complete().status_code, 400)
        self.begin("sessions")
        self.assertEqual(self.complete().url, "/account/")
        switch(22)
        self.assertEqual(self.client.post("/account/", {"action": "revoke"}).status_code, 422)
