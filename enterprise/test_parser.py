"""A valid 500-line file must survive partial pipe writes, including on macOS."""
from datetime import date, timedelta
from unittest import TestCase

from pilot import finance
from .parser import parse


def dense_csv(i):
    start = date(2024, 1, 1) + timedelta(days=5*i)
    return ("date,provider,amount,currency\n" + "".join(
        f"{start+timedelta(days=d)},Vendor{k},1.123456789012,USD\n"
        for d in range(5) for k in range(100))).encode()


class BoundedParser(TestCase):
    def test_full_capacity(self):
        data = parse(dense_csv(0), "csv")
        self.assertEqual(len(data["rows"]), 500)
        self.assertEqual(data["total"], "561.728394506")
        with self.assertRaises(finance.Hold):
            parse(dense_csv(0) + b"2024-01-05,Extra,1,USD\n", "csv")
