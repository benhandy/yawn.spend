"""Exercise real WSGI, worker and offline configuration in separate processes."""
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
from time import monotonic, sleep
import unittest

from django.core.exceptions import ImproperlyConfigured

from .hosted import profile

COMMAND = [sys.executable, "-m", "enterprise.runtime"]


class Configuration(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        ca = root / "ca.crt"
        certificate = ssl.create_default_context().get_ca_certs(binary_form=True)[0]
        ca.write_text(ssl.DER_cert_to_PEM_cert(certificate))
        clean = {k: v for k, v in os.environ.items()
                 if not k.startswith(("YAWN_", "DJANGO_", "SPEND_", "PG")) and k != "DATABASE_URL"}
        self.env = dict(clean, YAWN_ENV="hosted-check", YAWN_APP_ORIGIN="https://app.example.test",
                        YAWN_DB_HOST="db.example.test", YAWN_DB_NAME="spend", YAWN_DB_USER="runtime",
                        YAWN_DB_CA_FILE=str(ca))
        for name in ("YAWN_DB_PASSWORD_FILE", "YAWN_SECRET_KEY_FILE"):
            path = root / name
            path.touch(mode=0o600)
            path.write_text(secrets.token_urlsafe(64))
            self.env[name] = str(path)

    def test_deployment_checks_and_refusal_to_serve(self):
        settings = profile(self.env)
        self.assertEqual(settings["AUTHENTICATION_BACKENDS"], [])
        self.assertTrue(settings["SESSION_COOKIE_SECURE"])
        self.assertEqual(settings["DATABASES"]["default"]["OPTIONS"]["sslmode"], "verify-full")
        for action, expected in (("preflight", 0), ("web", 1), ("worker", 1)):
            result = subprocess.run([*COMMAND, action], env=self.env, capture_output=True,
                                    timeout=10, text=True)
            self.assertEqual(result.returncode, expected, result.stdout)
            self.assertFalse(result.stderr)
            self.assertNotIn(settings["SECRET_KEY"], result.stdout)
            if not expected:
                report = json.loads(result.stdout)
                self.assertFalse(report["hosting_enabled"])
                self.assertEqual(report["warnings"], ["security.W005", "security.W021"])

    def test_incomplete_or_unsafe_configuration(self):
        for key in ("YAWN_DB_HOST", "YAWN_DB_NAME", "YAWN_DB_USER", "YAWN_APP_ORIGIN",
                    "YAWN_DB_CA_FILE", "YAWN_SECRET_KEY_FILE", "YAWN_DB_PASSWORD_FILE"):
            with self.subTest(missing=key), self.assertRaises(ImproperlyConfigured):
                profile(self.env | {key: ""})
        for change in [
            dict(YAWN_APP_ORIGIN="http://app.example.test"),
            dict(YAWN_APP_ORIGIN="https://*.example.test"),
            dict(YAWN_APP_ORIGIN="https://app.example.test/signup/"),
            dict(YAWN_DB_HOST="/tmp/db"), dict(YAWN_DB_HOST="127.0.0.1"),
            dict(YAWN_DB_USER="postgres"), dict(YAWN_DB_USER="workspace"),
            dict(YAWN_DB_USER="spend_production_migrate"), dict(YAWN_DB_HOST="app.example.test"),
            dict(YAWN_DB_HOST="db.local"), dict(YAWN_ENV="local"), dict(YAWN_RUNTIME="stage-test"),
            dict(YAWN_SITE_PROFILE="release", YAWN_SITE_ORIGIN=self.env["YAWN_APP_ORIGIN"]),
            dict(YAWN_ENROLLMENT="open"), dict(YAWN_DB_PASSWORD="inline"), dict(DATABASE_URL="inline"),
            dict(PGSERVICE="other"), dict(PGHOSTADDR="127.0.0.1"), dict(PGSSLMODE="disable"),
            dict(DJANGO_SETTINGS_MODULE="enterprise.settings"),
            dict(YAWN_DB_PASSWORD_FILE=self.env["YAWN_SECRET_KEY_FILE"]),
        ]:
            with self.subTest(key=next(iter(change))), self.assertRaises(ImproperlyConfigured):
                profile(self.env | change)
        Path(self.env["YAWN_SECRET_KEY_FILE"]).chmod(0o644)
        with self.assertRaises(ImproperlyConfigured):
            profile(self.env)
        Path(self.env["YAWN_DB_CA_FILE"]).write_text("invalid")
        with self.assertRaises(ssl.SSLError):
            profile(self.env)

    def test_refuse_untrusted_mounts(self):
        password = Path(self.env["YAWN_DB_PASSWORD_FILE"])
        alias = password.with_name("alias")
        alias.symlink_to(password)
        with self.assertRaises(ImproperlyConfigured):
            profile(self.env | {"YAWN_DB_PASSWORD_FILE": str(alias)})
        alias.unlink()
        alias.hardlink_to(password)
        with self.assertRaises(ImproperlyConfigured):
            profile(self.env)
        alias.unlink()
        password.chmod(0o700)
        with self.assertRaises(ImproperlyConfigured):
            profile(self.env)
        password.chmod(0o600)
        original = password.read_bytes()
        for value in (b"short", b"a" * 4097, original + b"\nextra", original + b"\xff"):
            password.write_bytes(value)
            with self.assertRaises(ImproperlyConfigured):
                profile(self.env)
        password.write_bytes(original)
        password.chmod(0o400)
        profile(self.env)
        ca = Path(self.env["YAWN_DB_CA_FILE"])
        ca.chmod(0o666)
        with self.assertRaises(ImproperlyConfigured):
            profile(self.env)
        ca.chmod(0o644)
        ca.write_text(ca.read_text() + "-----BEGIN PRIVATE KEY-----\n")
        with self.assertRaises(ImproperlyConfigured):
            profile(self.env)


class Rehearsal(unittest.TestCase):
    def process(self, action):
        child = subprocess.Popen([*COMMAND, action], env=dict(os.environ, YAWN_WEB_PORT=str(self.port)))
        self.addCleanup(child.wait, timeout=5)
        self.addCleanup(child.terminate)
        return child

    def get(self, path):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            self.assertIn("no-store", response.getheader("Cache-Control", ""))
            return response.status, response.read()
        finally:
            connection.close()

    def wait_for(self, status):
        deadline = monotonic() + 10
        while monotonic() < deadline:
            self.assertIsNone(self.web.poll())
            try:
                code, body = self.get("/health/ready/")
                if code == status:
                    self.assertEqual(json.loads(body), {"status": "ready" if code == 200 else "unavailable"})
                    return
            except ConnectionRefusedError:
                pass
            sleep(0.1)
        self.fail(f"Readiness never returned {status}")

    def diagnostic(self, running):
        result = subprocess.run([*COMMAND, "diagnose"], env=dict(os.environ, YAWN_WEB_PORT=str(self.port)),
                                capture_output=True, check=False, timeout=10)
        self.assertEqual(result.returncode, 0 if running else 1)
        self.assertEqual(json.loads(result.stdout), dict(event="local_diagnostics", hosting_enabled=False,
                         checks=dict(runtime_role=True, row_policies=True, worker=running, migrations=True,
                                     deletion_ledger=True, imports_enabled=True)))

        extended = subprocess.run([*COMMAND, "operations"], env=dict(os.environ, YAWN_WEB_PORT=str(self.port)),
                                  capture_output=True, check=False, timeout=10)
        self.assertEqual(extended.returncode, result.returncode)
        data = json.loads(extended.stdout)
        self.assertEqual(set(data), {"event", "checks", "hosting_enabled", "operations"})
        self.assertEqual(data["event"], "local_operations")
        self.assertIs(data["hosting_enabled"], False)
        self.assertEqual(data["checks"], json.loads(result.stdout)["checks"])
        summary = data["operations"]
        self.assertEqual(set(summary), {"imports", "local_storage", "last_24_utc_buckets", "signals"})
        self.assertEqual(set(summary["imports"]), {"queued", "running", "failed", "held", "oldest_incomplete_seconds"})
        self.assertIs(summary["local_storage"]["freshness_verified"], False)
        self.assertEqual("check_worker_lease" in summary["signals"], not running)

    def test_worker_dependency(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        lease = Path(f"private/enterprise/worker-{self.port}.lock")
        self.addCleanup(lease.unlink, missing_ok=True)
        self.web = self.process("web")
        self.wait_for(503)
        self.assertEqual(self.get("/health/live/")[0], 200)
        self.assertEqual(self.get("/login/")[0], 200)
        worker = self.process("worker")
        self.wait_for(200)
        self.diagnostic(True)
        # A blocked worker retains its lock but stops advancing its heartbeat.
        worker.send_signal(signal.SIGSTOP)
        try:
            os.waitpid(worker.pid, os.WUNTRACED)
            os.utime(lease, (0, 0))
            self.assertEqual(self.get("/health/ready/")[0], 503)
        finally:
            worker.send_signal(signal.SIGCONT)
        self.wait_for(200)
        worker.terminate()
        worker.wait(timeout=5)
        self.wait_for(503)
        self.diagnostic(False)
        self.assertEqual(self.get("/health/live/")[0], 200)
