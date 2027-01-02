from datetime import timedelta
from unittest import TestCase

from .watch_delay import compare
from .watch_math import scenario


class Timing(TestCase):
    def test_same_cut_different_start(self):
        self.assertEqual(compare(*scenario(1), "5000"), {
            "now": "$167,500", "later": "$188,500", "difference": "$21,000",
            "over": "$8,500", "now_over": "$0",
        })

    def test_cents_survive_weekly_average(self):
        policy, rows, today = scenario(1)
        rows[-1][1] = "8000.01"
        result = compare(policy, rows, today, "5000.01")
        self.assertEqual(result["difference"], "$20,999.94")
        self.assertEqual(result["later"], "$188,500.11")
        self.assertEqual(result["over"], "$8,500.11")

    def test_no_guess_for_unusable_targets_or_evidence(self):
        policy, rows, today = scenario(1)
        for bad in ("0", "8000", "1.234", "5e3", "-1", "", None):
            with self.assertRaises(ValueError):
                compare(policy, rows, today, bad)
        for changed, when in ((dict(kind="credits"), today), (dict(paused=True), today),
                              (dict(freshness=2), today + timedelta(days=1)),
                              (dict(end="2026-04-21"), today)):
            with self.assertRaises(ValueError):
                compare(policy | changed, rows, when, "5000")

    def test_target_must_be_possible_at_cent_precision(self):
        from .daily_review import available_target
        from .watch_math import evaluate
        policy, rows, today = scenario(1)
        for amount, possible in (("0", False), ("0.01", False), ("0.02", True)):
            days = [[d, amount] for d, _ in rows]
            self.assertEqual(available_target(policy, days, evaluate(policy, days, today), today), possible)
