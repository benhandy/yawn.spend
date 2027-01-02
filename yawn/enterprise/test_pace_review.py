from datetime import timedelta
from unittest import TestCase

from .pace_review import explain
from .watch_math import evaluate, scenario


class PaceReview(TestCase):
    def snapshot(self, stage=1, lag=0, **options):
        policy, rows, day = scenario(stage)
        policy.update(options)
        state = dict(policy=policy, rows=rows, result=evaluate(policy, rows, day + timedelta(days=lag)))
        return state, dict(status="stale" if lag else "current", lag=lag, cutoff=rows[-1][0])

    def test_agreement_divergence_and_close(self):
        self.assertIn("agree", explain(*self.snapshot(0))["title"])
        item = explain(*self.snapshot())
        self.assertEqual(item["sheet"], "$187,500")
        self.assertEqual(item["outlook"], "$215,500")
        self.assertIn("$28,000 above", item["title"])
        self.assertIn("Only the outlook", explain(*self.snapshot(limit="200000"))["message"])
        self.assertIn("28,000 credits", explain(*self.snapshot(kind="credits"))["title"])
        self.assertFalse(explain(*self.snapshot(3)))

    def test_delay_and_replacement_do_not_invent_a_comparison(self):
        state, coverage = self.snapshot(lag=3)
        self.assertIn("3-day response", explain(state, coverage)["message"])
        self.assertNotIn("sheet", explain(state, coverage))
        state, coverage = self.snapshot(lag=1, freshness=2)
        self.assertNotIn("sheet", explain(state, coverage | dict(status="delayed")))
        state, coverage = self.snapshot()
        for status in ("clock", "review", "held", "paused", "overdue", "retry"):
            self.assertFalse(explain(state, coverage | dict(status=status)))
        self.assertFalse(explain(state, coverage | dict(cutoff="2026-04-07")))
