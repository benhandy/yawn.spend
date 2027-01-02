import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from django.test import SimpleTestCase

from . import cold_recovery as cold, recovery


class Rotation(SimpleTestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()
        self.reference = uuid4()
        self.source = [root / name for name in recovery.CUSTODY]
        self.target = [root / ("new-" + name) for name in recovery.CUSTODY]
        self.ledger = ledger = root / "separate" / "ledger"
        for path in self.source + self.target + [ledger.parent]:
            path.mkdir(mode=0o700)
        ledger.touch(mode=0o600)
        config = self.settings(STATE=root / "absent", RECEIPT_FILE=str(ledger))
        config.enable()
        self.addCleanup(config.disable)
        env = patch.dict(os.environ, dict(zip(recovery.CUSTODY, map(str, self.source))))
        env.start()
        self.addCleanup(env.stop)
        key = Fernet.generate_key()
        self.old = Fernet(key)
        cold.write_new(recovery.key_path(), key)
        self.archive = self.source[0] / f"{self.reference}.backup"
        cold.write_new(self.archive, self.old.encrypt_at_time(b"archive", 100))
        cold.write_new(self.source[2] / "current", self.old.encrypt_at_time(b"ledger", 120))
        self.original = recovery.materials(self.reference)

    def test_copy_preserves_both_timestamps_and_source(self):
        cold.rotate_copy(self.reference, self.original, self.target)
        new = Fernet((self.target[1] / "recovery.key").read_bytes())
        for path, data, when in ((self.target[0] / self.archive.name, b"archive", 100),
                                 (self.target[2] / "current", b"ledger", 120)):
            sealed = path.read_bytes()
            self.assertEqual(new.decrypt(sealed), data)
            self.assertEqual(new.extract_timestamp(sealed), when)
            with self.assertRaises(InvalidToken):
                self.old.decrypt(sealed)
        with self.assertRaises(RuntimeError):
            cold.rotate_copy(self.reference, self.original, self.target)
        self.assertEqual(recovery.materials(self.reference), self.original)

    def test_second_restore_failure_never_changes_custody(self):
        with patch.object(cold, "verify", side_effect=[{}, recovery.Outdated()]):
            with self.assertRaises(recovery.Outdated):
                cold.drill(self.reference, self.target)
        self.assertEqual(recovery.materials(self.reference), self.original)

    def test_unsafe_paths_and_changed_input_block_rotation(self):
        for path in self.source + [self.target[1], self.ledger.parent]:
            with self.subTest(root=path), self.assertRaises(RuntimeError):
                cold.drill(self.reference, [path, *self.target[1:]])
        with patch.object(cold, "verify", side_effect=lambda _: self.archive.write_bytes(b"changed")):
            with self.assertRaisesRegex(RuntimeError, "inputs changed"):
                cold.drill(self.reference, self.target)
        self.assertFalse(any(list(folder.iterdir()) for folder in self.target))

    def test_no_ledger_or_nonprivate_or_linked_material(self):
        with self.settings(RECEIPT_FILE="/absent/ledger"), self.assertRaises(RuntimeError):
            cold.drill(self.reference, None)
        self.archive.chmod(0o644)
        with self.assertRaises(RuntimeError):
            recovery.materials(self.reference)
        self.archive.chmod(0o600)
        os.link(self.archive, self.target[0] / "copy")
        with self.assertRaises(RuntimeError):
            recovery.materials(self.reference)
