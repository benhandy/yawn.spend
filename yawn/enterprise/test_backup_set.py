import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase

from . import backup_set, recovery


class Generation(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name).resolve()
        self.paths = [self.base / key for key in recovery.CUSTODY]
        ledger = self.base / "ledger" / "receipts"
        for path in self.paths + [ledger.parent]:
            path.mkdir(mode=0o700)
        ledger.touch(mode=0o600)
        override = self.settings(STATE=self.base / "state", RECEIPT_FILE=str(ledger))
        override.enable()
        self.addCleanup(override.disable)
        env = patch.dict(os.environ, dict(zip(recovery.CUSTODY, map(str, self.paths))))
        env.start()
        self.addCleanup(env.stop)

    @patch.object(recovery, "verify", return_value={"promoted": False})
    @patch.object(recovery, "snapshot")
    @patch.object(backup_set, "source_inventory")
    def test_crash_or_new_write_never_advances_verified_pointer(self, source, snapshot, verify):
        reference = snapshot.return_value = uuid4()
        result = backup_set.create()
        latest = self.paths[2] / "latest-verified"
        generation = backup_set.marker(latest)
        self.assertEqual(str(generation), result["generation"])
        self.assertEqual(backup_set.recheck(generation)["generation"], str(generation))
        verify.assert_called_with(reference)
        verify.side_effect = InterruptedError
        with self.assertRaises(InterruptedError):
            backup_set.create()
        self.assertEqual(backup_set.marker(latest), generation)
        verify.side_effect = None
        source.side_effect = ["before", "after"]
        with self.assertRaises(RuntimeError):
            backup_set.create()
        self.assertEqual(backup_set.marker(latest), generation)
        self.assertEqual(recovery.custody(), tuple(self.paths))
        self.assertEqual(len(list(self.paths[2].glob("*/verified"))), 1)

    def test_rejects_absent_shared_and_symlinked_locations(self):
        with self.settings(RECEIPT_FILE=None), self.assertRaises(RuntimeError):
            backup_set.create()
        with patch.dict(os.environ, YAWN_ARCHIVES=str(self.base / "ledger")), self.assertRaises(RuntimeError):
            backup_set.create()
        name = uuid4()
        for path in self.paths:
            (path / str(name)).symlink_to(path)
        with self.assertRaises(RuntimeError):
            backup_set.recheck(name)

    def test_latest_generation_takes_priority_without_claiming_a_fresh_restore(self):
        from django.utils.timezone import now
        from . import diagnostics

        self.base.joinpath("state").mkdir(mode=0o700)
        generation, ref = uuid4(), uuid4()
        with backup_set.select(self.paths, generation, create=True) as (archive, keys, checks):
            backup_set.write_new(checks / "verified", str(ref).encode())
            backup_set.write_new(checks / "current", b"fiction")
            backup_set.write_new(keys / "recovery.key", b"fiction")
            sample = archive / f"{ref}.backup"
            backup_set.write_new(sample, b"fiction")
        backup_set._publish(self.paths[2], generation)
        current = now()
        future = current.timestamp() + 0.5
        os.utime(sample, (future, future))
        hint = diagnostics.storage(current)
        self.assertTrue(hint["generation_present"])
        self.assertFalse(hint["freshness_verified"])
        self.assertEqual(hint["archive_file_age_seconds"], -1)
        (keys / "recovery.key").unlink()
        self.assertTrue(diagnostics.storage(current)["storage_unavailable"])
