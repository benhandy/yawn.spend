"""No sockets, DB, TLS or provider. Exercise the same documents, pins and signed assertions as stage."""
from email.message import Message
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives import serialization as pem
from django.test import RequestFactory, SimpleTestCase, override_settings
import jwt

from . import issuer, managed, oidc

ORIGIN = "http://localhost:8773"


@override_settings(OIDC_ISSUER=ORIGIN, ISSUER=ORIGIN)
class Discovery(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.directory = Path(cls.enterClassContext(TemporaryDirectory()))
        for name in ("first", "second", "unknown"):
            folder = cls.directory / name
            issuer.prepare(folder)
            private = pem.load_pem_private_key((folder / "private.pem").read_bytes(), password=None)
            setattr(cls, name, private)

    def setUp(self):
        self.factory = RequestFactory()
        self.pins = {oidc.key_id(key.public_key()): key.public_key() for key in (self.first, self.second)}
        self.enterContext(self.settings(OIDC_PINS=self.pins, PUBLIC_KEYS=self.pins))

    def published(self):
        response = issuer.jwks(self.factory.get(oidc.KEYS))
        return json.loads(response.content)

    def token(self, key, **headers):
        now = int(time.time())
        data = dict(iss=ORIGIN, aud=issuer.CLIENT, sub="person-001", nonce="bound",
                    email=issuer.DIRECTORY["person-001"], email_verified=True, amr=["test"], iat=now, auth_time=now, exp=now + 90)
        return jwt.encode(data, key, algorithm="RS256", headers={"kid": oidc.key_id(key.public_key())} | headers)

    def test_rotation_overlap_retirement_and_no_stale_fallback(self):
        old, new = self.token(self.first), self.token(self.second)
        folder = self.directory / "second"
        previous = folder / "previous.pem"
        previous.write_bytes((self.directory / "first/public.pem").read_bytes())
        previous.chmod(0o600)
        self.addCleanup(previous.unlink, missing_ok=True)
        pins = oidc.public_keys(folder)
        self.assertEqual(pins, self.pins)
        with patch.object(managed, "_request", return_value=self.published()) as fetch:
            for token in (new, old):
                self.assertEqual(managed.claims(token, "bound", started=0)["sub"], "person-001")
            previous.unlink()
            with self.settings(PUBLIC_KEYS=oidc.public_keys(folder)):
                fetch.return_value = self.published()
            with self.assertRaises(ValueError):
                managed.claims(old, "bound", started=0)
            self.assertEqual(managed.claims(new, "bound", started=0)["sub"], "person-001")
            fetch.side_effect = TimeoutError
            with self.assertRaises(TimeoutError):
                managed.claims(new, "bound", started=0)

    def test_unknown_ambiguous_substituted_or_private_keys(self):
        first, second = self.published()["keys"]
        self.assertEqual(set(first), {"kty", "e", "n", "kid", "use", "alg"})
        for keys in ([], [second], [first, first], [first, {}], [first | {"n": second["n"]}],
                     [first | {"alg": "HS256"}], [first | {"use": "enc"}], [first | {"d": "private"}],
                     [first, oidc.jwk(self.unknown.public_key())]):
            with patch.object(managed, "_request", return_value={"keys": keys}), self.assertRaises(ValueError):
                managed.claims(self.token(self.first), "bound", started=0)
        with patch.object(managed, "_request", return_value=self.published()):
            for token in (self.token(self.unknown), self.token(self.first, jku="https://other.test/keys"),
                          self.token(self.first, kid="unknown"), self.token(self.first, typ="logout+jwt")):
                with self.assertRaises(ValueError):
                    managed.claims(token, "bound", started=0)
            with self.assertRaises(jwt.InvalidSignatureError):
                managed.claims(self.token(self.unknown, kid=first["kid"]), "bound", started=0)

    def test_discovery_cannot_redirect_a_code_or_downgrade_pkce(self):
        info = json.loads(issuer.discovery(self.factory.get(oidc.DISCOVERY)).content)
        with patch.object(managed, "_request", return_value=info) as fetch:
            self.assertTrue(managed.available())
            fetch.assert_called_once_with("/.well-known/openid-configuration")
        for key in ("issuer", "authorization_endpoint", "token_endpoint", "jwks_uri",
                    "code_challenge_methods_supported", "id_token_signing_alg_values_supported"):
            bad = info | {key: ["plain"] if isinstance(info[key], list) else "https://other.test"}
            with patch.object(managed, "_request", return_value=bad) as fetch:
                with self.assertRaises(ValueError):
                    managed.exchange("code", "verifier")
                fetch.assert_called_once_with(oidc.DISCOVERY)

    def test_only_bounded_unambiguous_json_over_loopback(self):
        for status, mime, body in ((302, "application/json", b"{}"), (200, "text/html", b"{}"),
                                   (200, "application/json", b'{"keys":[{"kid":0,"kid":1}]}'),
                                   (200, "application/json", b"{}" + b" " * 16383)):
            connection = Mock()
            response = connection.getresponse.return_value
            response.status, response.headers, response.read.return_value = status, Message(), body
            response.headers["Content-Type"] = mime
            with patch.object(managed, "HTTPConnection", return_value=connection) as transport:
                with self.assertRaises(ValueError):
                    managed._request(oidc.DISCOVERY)
                transport.assert_called_once_with("127.0.0.1", 8773, timeout=3)
                connection.request.assert_called_once_with("GET", oidc.DISCOVERY, headers={"Host": "localhost:8773"})
                connection.close.assert_called_once()

    def test_partner_pin_requires_its_exact_header_and_key_set_media_type(self):
        expected = next(iter(self.pins))
        keys = self.published()
        header = {"alg": "RS256", "kid": expected}
        self.assertIs(oidc.signing_key(header, keys, self.pins, node_profile=True), self.pins[expected])
        with self.assertRaises(ValueError):
            oidc.signing_key(header, keys, self.pins)
        for extra in (dict(typ="JWT"), dict(typ="logout+jwt"), dict(jku="https://unused.test")):
            with self.assertRaises(ValueError):
                oidc.signing_key(header | extra, keys, self.pins, node_profile=True)
        response = Mock(status=200, headers=Message())
        response.read.return_value = b'{"keys":[]}'
        response.headers["Content-Type"] = "application/jwk-set+json"
        with patch.object(managed, "HTTPConnection") as connection:
            connection.return_value.getresponse.return_value = response
            with self.assertRaises(ValueError):
                managed._request(oidc.KEYS)
            with self.settings(OIDC_NODE_PROVIDER=True):
                self.assertEqual(managed._request(oidc.KEYS), {"keys": []})
                with self.assertRaises(ValueError):
                    managed._request(oidc.DISCOVERY)
