"""Independent financial acceptance cases. No database or live provider required."""
from datetime import date, timedelta
from unittest import TestCase

from .watch_math import evaluate, scenario


class Monitoring(TestCase):
    def setUp(self):
        self.start = date(2024, 2, 27)
        self.policy = dict(start="2024-02-27", end="2024-03-02", kind="USD", limit="100",
                           scope="Lab", rate="", paused=False, threshold=75, freshness=0)

    def check(self, amounts, **changes):
        rows = [[(self.start + timedelta(days=i)).isoformat(), str(v)] for i, v in enumerate(amounts)]
        return evaluate(self.policy | changes, rows, self.start + timedelta(days=len(rows)))

    def test_enterprise_fixture(self):
        expected = [
            ("watch", "$31,500", "$135,000", ""),
            ("projected", "$87,500", "$215,500", "2026-04-26"),
            ("watch", "$122,500", "$167,500", ""),
            ("closed", "$167,500", "", ""),
        ]
        for i, row in enumerate(expected):
            result = evaluate(*scenario(i))
            self.assertEqual(tuple(result[k] for k in ("status", "used", "projected", "crossing")), row)
        forecast = evaluate(*scenario(1))
        self.assertEqual(forecast["cost"], "$35,500")
        self.assertEqual(forecast["sustainable"], "$5,781.25")
        self.assertEqual(forecast["remaining"], "$92,500")
        self.assertEqual(forecast["wait_cost"], "$15,531.25")

    def test_threshold_equality_is_distinct_from_overage(self):
        for value, status in [("74.99", "watch"), ("75", "threshold"), ("75.01", "threshold")]:
            self.assertEqual(self.check([value, 0, 0, 0])["status"], status)
        self.assertEqual(self.check([100], threshold=100)["status"], "threshold")
        self.assertEqual(self.check(["100.01"], threshold=100)["status"], "over")
        self.assertEqual(self.check([20, 20, 20])["crossing"], "")
        self.assertEqual(self.check([25, 25, 25])["crossing"], "2024-03-02")
        self.assertEqual(self.check([25, 25, 25, 25])["sustainable"], "$0")
        self.assertEqual(self.check([25, 25, 26, 25])["sustainable"], "")
        self.assertEqual(self.check([25, 25, 26, 25])["crossing"], "2024-03-01")
        self.assertEqual(self.check([25, 25, 26, 25, 0])["status"], "closed")

    def test_fractional_credit_rate_and_unpriced_pool(self):
        result = self.check([21, 21, 21], kind="credits", rate="0.025")
        self.assertEqual(result["cost"], "$0.12")  # 5 excess × 0.025, half to even
        self.assertEqual(self.check([21]*3, kind="credits")["cost"], "")
        self.assertEqual(self.check([21]*3, kind="credits", rate="0.000000001")["cost"], "<$0.01")
        self.assertEqual(self.check([0]*3)["projected"], "$0")
        self.assertEqual(self.check(["999999999999.99"]*3)["used"], "$2,999,999,999,999.97")

    def test_complete_days_only(self):
        policy, rows, today = scenario(1)
        for items in [rows[1:], rows + [rows[-1]], rows[::-1], rows + [[today.isoformat(), "0"]],
                      [["2026-04-01", "1.001"]], [["2026-04-01", "NaN"]]]:
            with self.assertRaises(ValueError):
                evaluate(policy, items, today)
        for change in [dict(limit="0"), dict(kind="EUR"), dict(rate="1"), dict(threshold=101),
                       dict(limit="1e99"), dict(scope=""), dict(start="2024-02-30")]:
            with self.assertRaises(ValueError):
                self.check([], **change)
        for items, status in [(rows[:-1], "stale"), ([], "missing")]:
            held = evaluate(policy, items, today)
            self.assertEqual(held["status"], status)
            self.assertFalse(held["projected"] or held["crossing"] or held["cost"])
        self.assertEqual(self.check([1, 2])["status"], "missing")
        self.assertEqual(self.check([1, 2, 3], paused=True)["status"], "paused")
