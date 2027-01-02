import time
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory
from .boundaries import managed_member
from .identity_fixture import CLIENT, ISSUER, Challenge
from .limits import local_identity
from .test_ops import Rehearsal


class Directory(Rehearsal):
    def test_scoped_login_and_assurance(self):
        owner = self.owner("Local")
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

        def issue(**overrides):
            challenge = Challenge(key.public_key(), {(ISSUER, "employee-17"): owner.user_id})
            now = int(time.time())
            fields = dict(iss=ISSUER, sub="employee-17", aud=CLIENT, nonce=challenge.nonce,
                          iat=now, exp=now + 90, amr=["mfa"])
            return challenge, jwt.encode(fields | overrides, key, algorithm="RS256")

        auth = issue()
        self.assertEqual(managed_member(*auth, owner.workspace_id), owner)
        with self.assertRaises(PermissionDenied):
            managed_member(*auth, owner.workspace_id)
        for invalid in [dict(amr=["pwd"]), dict(aud="elsewhere"), dict(nonce="other"),
                        dict(exp=1), dict(sub="unmapped"), dict(iss="https://other.test")]:
            with self.assertRaises(PermissionDenied):
                managed_member(*issue(**invalid), owner.workspace_id)
        with self.assertRaises(PermissionDenied):
            managed_member(*issue(), self.owner("Other").workspace_id)

    def test_local_backpressure_recovers(self):
        factory = RequestFactory()
        limited = local_identity(lambda request: "available")
        with patch("enterprise.limits.monotonic", return_value=10):
            for _ in range(40):
                self.assertEqual(limited(factory.post("/signup/")), "available")
            self.assertEqual(limited(factory.post("/signup/")).status_code, 429)
            self.assertEqual(limited(factory.get("/")), "available")
        with patch("enterprise.limits.monotonic", return_value=70):
            self.assertEqual(limited(factory.post("/signup/")), "available")
