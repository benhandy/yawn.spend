"""Offline relying-party exercise only. No HTTP callback or password fallback."""
import secrets
import threading
import time

import jwt
from django.core.exceptions import PermissionDenied

ISSUER = "https://identity.example.test"
CLIENT = "yawn-local-exercise"


class Challenge:
    """A local, single-use login transaction with an explicitly trusted public key."""

    def __init__(self, public_key, directory):
        self.public_key = public_key
        self.directory = dict(directory)
        self.nonce = secrets.token_urlsafe(32)
        self.deadline = time.monotonic() + 120
        self._consumed = False
        self._lock = threading.Lock()

    def verified_user_id(self, callback, *, require_mfa):
        with self._lock:
            if self._consumed or time.monotonic() >= self.deadline:
                raise PermissionDenied
            self._consumed = True
        if not isinstance(callback, str) or len(callback) > 8192:
            raise PermissionDenied
        try:
            claims = jwt.decode(callback, self.public_key, algorithms=["RS256"], issuer=ISSUER,
                                audience=CLIENT, options={"strict_aud": True, "require": [
                                    "iss", "sub", "aud", "iat", "exp", "nonce", "amr"]})
            if (claims["nonce"] != self.nonce or claims.get("azp", CLIENT) != CLIENT
                    or type(claims["iat"]) is not int or type(claims["exp"]) is not int
                    or not 0 < claims["exp"] - claims["iat"] <= 300
                    or not isinstance(claims["amr"], list)
                    or not all(isinstance(item, str) for item in claims["amr"])
                    or (require_mfa and "mfa" not in claims["amr"])):
                raise PermissionDenied
            return self.directory[(ISSUER, claims["sub"])]
        except (KeyError, TypeError, ValueError, OverflowError, jwt.InvalidTokenError):
            raise PermissionDenied from None
