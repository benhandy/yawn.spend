from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import publish


class Handoff(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        override = patch.object(publish, "ROOT", root)
        override.start()
        self.addCleanup(override.stop)
        self.export = root / "complete.csv"
        self.export.write_bytes(b"first\n")
        base = root / "enterprise/sources"
        base.mkdir(mode=0o700, parents=True)
        self.target = base / ("a" * 32) / "usage.csv"
        self.target.parent.mkdir(mode=0o700)

    def test_interruption_preserves_prior_file_and_cleans_up(self):
        publish.publish(self.export, self.target)
        self.assertEqual(self.target.stat().st_mode & 0o077, 0)
        self.export.write_bytes(b"second\n")
        with patch.object(publish.os, "replace", side_effect=OSError):
            with self.assertRaises(OSError):
                publish.publish(self.export, self.target)
        self.assertEqual(self.target.read_bytes(), b"first\n")
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])
        publish.publish(self.export, self.target)
        self.assertEqual(self.target.read_bytes(), b"second\n")

    def test_no_truncation_or_unapproved_destination(self):
        for target in [self.target.with_name("another.csv"), self.export, self.target.with_name("costs.json")]:
            with self.assertRaises(ValueError):
                publish.publish(self.export, target)
        for raw in [b"", b"unfinished", b"a"*65536 + b"\n"]:
            self.export.write_bytes(raw)
            with self.assertRaises(ValueError):
                publish.publish(self.export, self.target)
        self.assertFalse(self.target.exists())
        other = self.export.with_suffix(".json")
        other.write_bytes(b"{}")
        publish.publish(other, self.target.with_name("costs.json"))
        self.assertEqual(self.target.with_name("costs.json").read_bytes(), b"{}")

    def test_dated_folder_accepts_only_a_valid_date(self):
        for name in ("2026-02-29.csv", "2026-2-28.csv", "another.csv"):
            with self.assertRaises(ValueError):
                publish.publish(self.export, self.target.with_name(name))
        original = self.export.rename(self.export.with_name("2026-02-28.csv"))
        publish.publish(original, self.target.parent)
        self.assertEqual((self.target.parent / original.name).read_bytes(), b"first\n")
