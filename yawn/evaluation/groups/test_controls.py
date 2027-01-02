"""Sealed hand-scored source records. No dependence on application code."""
import csv
from decimal import Decimal
import hashlib
from pathlib import Path
import unittest

ROOT = Path(__file__).parent


class Ledger(unittest.TestCase):
    def test_files(self):
        for entry in (ROOT / "SHA256SUMS").read_text().splitlines():
            digest, name = entry.split()
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest)

    def test_postings(self):
        def read(name):
            with (ROOT / (name + ".csv")).open() as file:
                return list(csv.DictReader(file))

        original = read("ambiguous")
        counts = {}
        for row, reference in zip(original[:-1], "P1 P1 P1 O1 O2 A1 A2 A2 B1".split(), strict=True):
            counts.setdefault(row["provider"], {})[reference] = Decimal(row["amount"])
        expected = {name: sum(entries.values()) for name, entries in counts.items()}
        self.assertEqual(expected, dict(Pine=12, Oak=16, Ash=28, Bay=10))
        for name, total in (("baseline", 60), ("corrected", 66), ("wrong", 66)):
            rows = read(name)
            billed = {r["provider"]: Decimal(r["amount"]) for r in rows[:-1]}
            self.assertEqual(sum(billed.values()), total)
            self.assertEqual(Decimal(rows[-1]["amount"]), total)
            self.assertEqual(billed == expected, name == "corrected")
