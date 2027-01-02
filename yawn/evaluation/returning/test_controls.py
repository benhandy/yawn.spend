from hashlib import sha256
from pathlib import Path
from unittest import TestCase

from pilot import finance


class NextBill(TestCase):
    def test_source_key_and_followup(self):
        folder = Path(__file__).parent
        for entry in (folder / "SHA256SUMS").read_text().splitlines():
            digest, name = entry.split()
            self.assertEqual(sha256((folder / name).read_bytes()).hexdigest(), digest)
        a, b, c, d = [finance.parse((folder / (name + ".csv")).read_bytes(), "csv")
                      for name in ("first", "second", "third", "longer")]
        self.assertEqual([p["total"] for p in (a, b, c, d)], ["60.00", "72.00", "67.00", "80.00"])
        self.assertEqual(finance.review(a, b)["change"], "+12.00")
        outcome = finance.review(b, c)
        self.assertEqual(outcome["change"], "-5.00")
        self.assertEqual({r["provider"]: r["change"] for r in outcome["drivers"]},
                         {"Cedar": "-6.00", "Moss": "+1.00"})
        with self.assertRaises(finance.Hold):
            finance.review(c, d)
