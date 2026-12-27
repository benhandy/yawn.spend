import tempfile
from pathlib import Path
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
