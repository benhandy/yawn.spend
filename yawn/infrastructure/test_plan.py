import json
from pathlib import Path
import secrets
import ssl
import subprocess
import sys
import tempfile
import unittest

from .plan import assets, plan


class Release(unittest.TestCase):
    def test_refuse_mutable_targets_and_aliases(self):
        digest = "sha256:" + "c" * 64
        for target, ref in [("local", digest), ("production", "latest"), ("staging", ""), ("stage", digest)]:
            with self.assertRaises(ValueError):
                plan(target, ref, {})
        stages = [plan(name, digest, {}) for name in ("staging", "production")]
        self.assertNotEqual(stages[0]["secret_namespace"], stages[1]["secret_namespace"])
        for profile in stages:
            self.assertFalse(profile["enabled"])
            self.assertEqual(profile["database"]["sslmode"], "verify-full")
            self.assertEqual(profile["identity"]["registration"], "closed")
            for process in ("web", "worker"):
                service = profile["services"][process]
                self.assertNotIn("migration_password", service["mounts"])
                self.assertNotEqual(service["role"], profile["services"]["migration"]["role"])

    def test_private_or_incomplete_public_build_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(ValueError):
                assets(root)
            (root / "publisher.key").write_text("fictional")
            with self.assertRaises(ValueError):
                assets(root)


class Budget(unittest.TestCase):
    def test_six_estimates_with_separate_redundancy_and_identity_costs(self):
        from .economics import costs
        rows = list(costs())
        self.assertEqual([row[1] for row in rows], [0, 2, 10, 100, 1000, 10000])
        self.assertEqual([row[-1] for row in rows], [0, 62, 137, 209, 452, 2195])
        for row in rows:
            self.assertEqual(sum(row[4:-1]), row[-1])
        self.assertEqual(rows[-1][-4], 300)


class Operator(unittest.TestCase):
    def setUp(self):
        from cryptography.fernet import Fernet
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.path = root / "operator.json"
        self.groups = json.loads(Path(__file__).with_name("operator.example").read_text())
        anchor = ssl.create_default_context().get_ca_certs(binary_form=True)[0]
        values = {"database-ca.pem": ssl.DER_cert_to_PEM_cert(anchor),
                  "import-key": Fernet.generate_key().decode(),
                  "runtime-password": secrets.token_urlsafe(64),
                  "migration-password": secrets.token_urlsafe(64),
                  "django-key": secrets.token_urlsafe(64)}
        for name, value in values.items():
            path = root / name
            path.touch(mode=0o600)
            path.write_text(value)
        for group in self.groups.values():
            for key, item in group.items():
                if key.endswith("_FILE"):
                    group[key] = str(root / Path(item).name)
        self.path.touch(mode=0o600)

    def run_check(self, failed=None, *, target="staging", raw=None):
        self.path.write_text(json.dumps(self.groups) if raw is None else raw)
        result = subprocess.run([sys.executable, "-m", "infrastructure.preflight", target, str(self.path)],
                                capture_output=True, text=True, timeout=10)
        self.assertFalse(result.stderr)
        self.assertEqual(result.returncode, int(bool(failed)))
        expected = dict(target=target, hosting_enabled=False)
        if failed:
            expected.update(event="configuration_refused", check=failed)
        else:
            expected.update(event="offline_configuration_checked", warnings=["security.W005", "security.W021"])
        self.assertEqual(json.loads(result.stdout), expected)

    def test_offline_target_and_role_separation(self):
        self.run_check()
        self.run_check("roles_and_destinations", target="production")
        for name in ("web", "worker", "migration"):
            group = self.groups[name]
            group["YAWN_DB_USER"] = group["YAWN_DB_USER"].replace("staging", "production")
        self.run_check(target="production")
        self.groups["migration"]["YAWN_DB_USER"] = self.groups["web"]["YAWN_DB_USER"]
        self.run_check("roles_and_destinations", target="production")

    def test_refuse_unexpected_or_inconsistent_process_fields(self):
        raw = json.dumps(self.groups)
        self.run_check("process_fields", raw=raw.replace('"site":', '"site": {}, "site":'))
        for name, key in (("site", "YAWN_DB_PASSWORD_FILE"), ("migration", "YAWN_SECRET_KEY_FILE"),
                          ("worker", "YAWN_ISSUER_DIR"), ("web", "PGPASSWORD")):
            with self.subTest(name=name, key=key):
                self.groups[name][key] = "never disclose this"
                self.run_check("process_fields")
                del self.groups[name][key]
        for name, key in (("site", "YAWN_APP_ORIGIN"), ("worker", "YAWN_IMPORT_KEY_FILE"),
                          ("migration", "YAWN_DB_HOST"), ("migration", "YAWN_DB_CA_FILE")):
            with self.subTest(name=name, key=key):
                self.groups[name][key] += ".other"
                self.run_check("roles_and_destinations")
                self.groups[name][key] = self.groups[name][key].removesuffix(".other")

    def test_refuse_distinct_files_with_reused_values_and_bad_queue_key(self):
        password = Path(self.groups["migration"]["YAWN_DB_PASSWORD_FILE"])
        for name in ("YAWN_DB_PASSWORD_FILE", "YAWN_SECRET_KEY_FILE", "YAWN_IMPORT_KEY_FILE"):
            password.write_bytes(Path(self.groups["web"][name]).read_bytes())
            self.run_check("credentials_and_trust")
        password.write_text(secrets.token_urlsafe(64))
        Path(self.groups["web"]["YAWN_IMPORT_KEY_FILE"]).write_text(secrets.token_urlsafe(64))
        self.run_check("credentials_and_trust")
