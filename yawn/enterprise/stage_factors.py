"""Single-process challenge for the destructive, synthetic stage check only.

The browser robot receives a passphrase and a short list of one-use numbers.
Neither is the private issuer key. No authenticator secret goes to the app.
"""
import json
import os
import secrets
from threading import Lock
import time

from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.twofactor.hotp import HOTP
from django.contrib.auth.hashers import PBKDF2PasswordHasher

CLASS = "urn:yawn:rehearsal:password-and-counter"
METHODS = ["pwd", "otp", "mfa"]


def required():
    mode = os.environ.get("YAWN_FACTOR_CHECK", "off")
    if mode == "off":
        return False
    if mode != "required" or os.getenv("YAWN_FRESH_CHECK") != "1":
        raise ValueError("Factor exercise requires the fresh isolated stage")
    return True


class Challenges:
    """One lock serializes verification and counter advance for the local issuer."""

    def __init__(self, subjects, target):
        self.remaining = {}
        self.lock = Lock()
        self.hasher = PBKDF2PasswordHasher()
        simulated = {}
        for subject in subjects:
            passphrase = secrets.token_urlsafe(24)
            counter = HOTP(secrets.token_bytes(32), 8, SHA256())
            encoded = self.hasher.encode(passphrase, self.hasher.salt())
            self.remaining[subject] = [encoded, counter, 0, 0, 0]
            simulated[subject] = dict(passphrase=passphrase,
                                       codes=[counter.generate(n).decode() for n in range(8)])
        # Always fresh. Restart requires a new disposable run.
        with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
            json.dump(simulated, file)

    def accept(self, subject, fields):
        with self.lock:
            record = self.remaining[subject]
            encoded, counter, index, failures, until = record
            now = time.monotonic()
            if failures >= 5 and now < until or index >= 8:
                return False
            if now >= until:
                record[3:5] = [0, now + 60]
            passwords, codes = fields.getlist("passphrase"), fields.getlist("number")
            if (len(passwords) != 1 or len(codes) != 1 or len(passwords[0]) > 128
                    or not self.hasher.verify(passwords[0], encoded)
                    or not codes[0].isascii()
                    or not secrets.compare_digest(counter.generate(index), codes[0].encode())):
                record[3] += 1
                return False
            record[2:5] = [index + 1, 0, 0]
            return True
