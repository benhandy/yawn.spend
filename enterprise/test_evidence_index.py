"""Check preservation of historical correction controls across in-memory runs."""
from hashlib import sha256
from random import Random
from unittest import TestCase
from unittest.mock import patch

from . import evidence_index, full_bill
from .delivery_files import Expansion


class BatchControls(TestCase):
    @patch.object(evidence_index, "BATCH", 23)
    def test_legacy_hashes_and_row_order(self):
        rng = Random(1976)
        for size in (1, 22, 23, 24, 46, 50, 2000):
            records = [sha256(rng.randbytes(2)).digest() for _ in range(size)]
            expected = sha256(b"".join(sorted(records))).hexdigest()
            for source in [records, list(reversed(records)), rng.sample(records, len(records))]:
                runs = evidence_index.SortedRecords(32)
                for key in source:
                    runs.append(key)
                self.assertEqual(expected, runs.digest())

    @patch.object(evidence_index, "BATCH", 7)
    def test_duplicate_on_other_side_of_boundary(self):
        for row in (8, 9, 16, 22):
            seen = evidence_index.PostingIds()
            with self.assertRaisesRegex(ValueError, f"duplicate at row {row}"):
                for number in range(2, row + 1):
                    key = sha256(str(2 if number == row else number).encode()).digest()
                    seen.add(key, number)
                seen.verify()

    def test_exact_interval_order_including_last_row(self):
        def packed(start, end, number):
            return ((start * 131072 + end) * 16777216) + number
        for ends, expected in [((3, 7), (0, 0)), ((2, 7), (1, 0)), ((4, 8), (0, 2))]:
            intervals = [packed(7, 86400, 6), packed(0, ends[0], 2), packed(3, ends[1], 1000001)]
            result = full_bill.interval_review({(0, 1): intervals})
            self.assertEqual((result["interval_gaps"], result["overlapping_rows"]), expected)
            if expected[0]:
                self.assertEqual(result["interval_row"], 1000001)

    def test_shared_caps_stay_unchanged(self):
        self.assertEqual(Expansion().limit, 320_000_000)
        self.assertEqual(Expansion(local=True).limit, 768_000_000)
        self.assertEqual((full_bill.MAX_INDEX, full_bill.MAX_ROWS), (8_000_000, 100_000))
