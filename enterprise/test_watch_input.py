from datetime import date
from unittest import TestCase

from django.core.files.uploadedfile import SimpleUploadedFile

from .watch_input import sample_policy, sample_rows, snapshot


class Snapshot(TestCase):
    def test_daily_contract(self):
        today = date(2026, 4, 15)
        policy = sample_policy(today)
        rows = sample_rows(policy, today)
        self.assertEqual(len(rows), 14)
        self.assertEqual(sum(int(value) for _, value in rows), 87500)
        self.assertEqual(sample_rows(policy, date(2026, 6, 1))[-1], ["2026-04-30", "5000"])
        header = "date,scope,unit,amount\n"
        first = "2026-04-01,Northstar / production,USD,4500.00\n"
        def parse(text):
            return snapshot(SimpleUploadedFile("demo.csv", text.encode()), policy)
        self.assertEqual(parse(header + first), rows[:1])
        for raw in [header, first, header + first * 2, header + first.replace("01,", "02,"),
                    header + first.replace("USD", "EUR"), header + first.replace("production", "test"),
                    header + first.replace(".00", ".001"), header + first.replace("4500.00", "1e3"),
                    header + first.replace("4500", "-1"), header + first * 2000]:
            with self.subTest(raw=raw[:80]), self.assertRaises(ValueError):
                parse(raw)
