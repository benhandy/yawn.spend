from datetime import date
from unittest import TestCase

from .review_signal import changes, guidance
from .watch_math import evaluate


class ReviewSignal(TestCase):
    def setUp(self):
        self.policy = dict(scope="Lab", start="2026-01-01", end="2026-01-14",
                           limit="200", threshold=95, rate="", kind="USD", freshness=0, paused=False)
        self.rows = [[f"2026-01-{day:02d}", str(n)]
                     for day, n in enumerate([10, 10, 10, 60, 10, 10, 10], 1)]
        self.coverage = dict(current=True, cutoff="2026-01-07")

    def snapshot(self):
        result = evaluate(self.policy, self.rows, date(2026, 1, 8))
        return dict(rows=self.rows, result=result, policy=self.policy)

    def test_future_rate_only_and_exact_balance(self):
        example = guidance(self.snapshot(), self.coverage)
        self.assertEqual(example["next_day"], "2026-01-08")
        self.assertEqual(example["spike"], dict(day="2026-01-04", peak="$60",
            pace="$10", days=7, outcome="$10 left", close="$190"))
        self.policy.update(kind="credits", limit="189.999999")
        self.assertEqual(guidance(self.snapshot(), self.coverage)["spike"]["outcome"],
                         "0.000001 credits over")

    def test_no_stale_planned_or_ambiguous_example(self):
        state = self.snapshot()
        for change in (dict(current=False), dict(cutoff="2026-01-06")):
            self.assertIsNone(guidance(state, self.coverage | change))
        self.policy["plans"] = {"2026-01-11": {}}
        self.assertIsNone(guidance(state, self.coverage)["spike"])
        del self.policy["plans"]
        self.rows[0][1] = "60"
        self.assertIsNone(guidance(self.snapshot(), self.coverage)["spike"])

    def test_hold_precedes_reassurance_and_archive_stops_timeline(self):
        old = self.snapshot() | dict(action="import", version=1, at="2026-01-08")
        new = old | dict(version=2, notice="Owner", result=dict(
            status="watch", delayed=True, headline="Reporting behind."))
        history = [new, old, dict(archived=True), new, old]
        self.assertEqual([m["text"] for m in changes(history, False)], ["Reporting behind"])
        self.assertIn("Local notice", next(changes(history, True))["text"])
