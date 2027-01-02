from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.db import transaction
from django.test import SimpleTestCase

from pilot import finance, store

from . import ops, recovery
from .test_ops import Rehearsal


class Continuity(SimpleTestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.metrics = self.root / "metrics"
        self.state = self.root / "state"
        self.state.mkdir(mode=0o700)
        state = self.settings(STATE=self.state, OPS_PATH=self.metrics)
        state.enable()
        self.addCleanup(state.disable)

    def test_split_custody(self):
        env = {name: str(self.root / name) for name in recovery.CUSTODY}
        for path in env.values():
            Path(path).mkdir(mode=0o700)
        with patch.dict("os.environ", env):
            self.assertEqual(recovery.vault(), self.root / "YAWN_ARCHIVES")
            self.assertEqual(recovery.key_path(), self.root / "YAWN_RECOVERY_KEYS/recovery.key")
            for bad in ("", "relative", str(self.state), env["YAWN_CHECKPOINTS"]):
                with self.subTest(value=bad), patch.dict("os.environ", YAWN_ARCHIVES=bad):
                    with self.assertRaises(RuntimeError):
                        recovery.custody()
            Path(env["YAWN_CHECKPOINTS"]).chmod(0o755)
            with self.assertRaises(RuntimeError):
                recovery.custody()

    def test_freshness(self):
        self.assertEqual(recovery.freshness(100, 105, 1000), (900, 895))
        for archive, checkpoint in [(99, 999), (100, 99), (100, 1001), (1001, 1001),
                                    (100, float("nan"))]:
            with self.assertRaises(recovery.Outdated):
                recovery.freshness(archive, checkpoint, 1000)

    def test_bounded_alerts(self):
        self.assertEqual(ops.alerts(self.metrics), ["counters_unavailable"])
        with patch("enterprise.ops.time", return_value=3600):
            ops.observe("held", 15000)
            self.assertEqual(ops.alerts(self.metrics), [])
            ops.observe("purge_failed")
            ops.observe("queue_delay", 15001)
            self.assertEqual(ops.alerts(self.metrics), ["purge_failed", "slow_import"])
        with patch("enterprise.ops.time", return_value=10800):
            self.assertEqual(ops.alerts(self.metrics), ["no_recent_samples"])
            self.assertIn("purge_failed", ops.summary(self.metrics))


class Reconciliation(Rehearsal):
    def test_policy_and_followup_in_checkpoint(self):
        owner = self.owner("Fictional")
        data = finance.parse(b"date,provider,amount,currency\n2025-01-01,Pine,1,USD\n", "csv")
        revision = store.save(owner, 0, data)
        initial = recovery.inventory()
        with transaction.atomic():
            store._workspace(owner, write=True)
            revision.followup = {"status": "open"}
            revision.save(update_fields=["followup"])
        changed = recovery.inventory()
        self.assertNotEqual(changed["digest"], initial["digest"])
        owner.workspace.pilot = {"stage": "review"}
        owner.workspace.save(update_fields=["pilot"])
        self.assertNotEqual(changed["digest"], recovery.inventory()["digest"])


class Quarantine(Rehearsal):
    def test_restored_owner_coordinates_confer_no_live_authority(self):
        from uuid import uuid4
        from django.contrib.auth.models import User
        from .models import Membership

        owner = self.owner("Owner")
        owner.directory_id = uuid4()
        owner.save()
        User.objects.filter(pk=owner.user_id).update(is_staff=True, is_superuser=True)
        Membership.objects.create(role="reviewer", workspace=owner.workspace,
                                  user=User.objects.create_user("reader"), can_export=True)
        recovery._isolate_access()
        owner.refresh_from_db()
        self.assertEqual(Membership.objects.count(), 1)
        self.assertIsNone(owner.directory_id)
        self.assertFalse(owner.can_export)
        for user in User.objects.all():
            self.assertFalse(user.has_usable_password() or user.is_staff or user.is_superuser or user.is_active)


class BoundedBackup(SimpleTestCase):
    def test_piped_dump_boundary_and_partial_failure(self):
        import sys

        def dump(script, **kwargs):
            return recovery._bounded_dump("/tmp/unused", [sys.executable, "-c", script], **kwargs)

        with patch.object(recovery, "LIMIT", 128):
            self.assertEqual(dump("print('x'*127)"), b"x" * 127 + b"\n")
            with self.assertRaisesRegex(RuntimeError, "limit"):
                dump("print('x'*128)")
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                dump("import time; time.sleep(5)", timeout=0.1)
            with self.assertRaisesRegex(RuntimeError, "^Snapshot failed$"):
                dump("print('partial output'); raise RuntimeError('private')")
            with self.assertRaisesRegex(RuntimeError, "^Snapshot failed$"):
                dump("pass")
