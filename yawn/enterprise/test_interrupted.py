"""Independent notice scenarios at fresh, expired and recovered cutoffs."""
from datetime import date, timedelta
from unittest import TestCase

from .watch_math import evaluate
from .watch_priority import transition


class Interrupted(TestCase):
    def setUp(self):
        self.start = date(2028, 2, 25)
        self.policy = dict(scope="Synthetic", kind="USD", start=str(self.start), end="2028-03-25",
                           threshold=95, limit="120", freshness=0)
        self.old = dict(result={}, policy={}, active=False, acknowledged=False, peak=0)

    def check(self, day, length, corrected=False, price="10"):
        rows = [[str(self.start + timedelta(days=i)), price] for i in range(length)]
        result = evaluate(self.policy, rows, self.start + timedelta(days=day))
        state = transition(self.old, self.policy, result, corrected)
        self.old = dict(state, policy=self.policy.copy(), result=result, acknowledged=True)
        return state

    def test_gap_advance_then_urgency_and_threshold(self):
        self.assertFalse(self.check(3, 3)["notice"])
        self.assertTrue(self.check(4, 3)["notice"])
        self.assertFalse(self.old["result"]["outlook"])
        self.assertFalse(self.check(5, 3)["notice"])
        # Six days available at recovery, before the normal seven-day history.
        self.assertIn("within a week", self.check(6, 6)["rationale"])
        self.assertFalse(self.check(7, 7)["notice"])
        self.assertTrue(self.check(8, 7)["notice"])
        self.assertIn("three days", self.check(9, 9)["rationale"])
        self.assertTrue(self.check(10, 9)["notice"])
        restored = self.check(11, 11)
        self.assertFalse(restored["notice"] or restored["acknowledged"])
        self.assertTrue(restored["actionable"])
        self.assertIn("exhausted", self.check(12, 12)["rationale"])
        self.assertIn("over", self.check(13, 13)["notice"])

    def test_no_early_promotion_without_a_gap(self):
        self.assertFalse(self.check(6, 6)["notice"])

    def test_no_promotion_with_lag(self):
        self.policy["freshness"] = 1
        self.assertTrue(self.check(5, 3)["notice"])
        self.assertFalse(self.check(6, 5)["notice"])

    def test_corrections_terms_and_material_escalation_interrupt(self):
        self.assertTrue(self.check(7, 7)["notice"])
        self.assertTrue(self.check(8, 7)["notice"])
        self.assertIn("Corrected evidence", self.check(9, 9, corrected=True)["notice"])
        self.check(10, 9)
        self.policy["limit"] = "115"
        self.assertTrue(self.check(11, 11)["notice"])

    def test_recovery_does_not_consume_response_or_material_rise(self):
        self.policy.update(limit="200", lead_days=7)
        self.check(7, 7)
        self.check(9, 7)
        self.assertIn("7 calendar days", self.check(13, 13)["rationale"])
        self.check(14, 13)
        self.assertFalse(self.check(15, 15)["notice"])

    def test_new_material_increase_after_gap(self):
        self.policy.update(limit="250")
        self.check(7, 7)
        self.check(8, 7)
        result = evaluate(self.policy, [[str(self.start + timedelta(days=i)), "10" if i < 7 else "20"]
                                       for i in range(9)], self.start + timedelta(days=9))
        self.assertIn("bands", transition(self.old, self.policy, result)["rationale"])

    def test_acknowledging_stale_data_never_reviews_a_fresh_threshold(self):
        self.policy.update(limit="10", threshold=90)
        self.check(2, 1, price="9")
        rows = [[str(self.start), "9"], [str(self.start + timedelta(days=1)), "0"]]
        fresh = evaluate(self.policy, rows, self.start + timedelta(days=2))
        self.assertEqual(fresh["status"], "threshold")
        state = transition(self.old, self.policy, fresh)
        self.assertTrue(state["actionable"])
        self.assertFalse(state["acknowledged"])

    def test_extra_warning_requires_both_dates_within_a_week(self):
        self.check(4, 3)
        result = dict(status="projected", through="2028-02-29", headline="Conditional",
                      method="Recent average · v1", outlook_exact="130", projected_exact="140",
                      outlook_risk=True, projected_risk=True, risk_band=11, outlook_band=10,
                      crossing="2028-03-06", outlook_crossing="2028-03-09", urgent=False)
        self.assertFalse(transition(self.old, self.policy, result)["notice"])
        result["outlook_crossing"] = "2028-03-08"
        self.assertIn("within a week", transition(self.old, self.policy, result)["rationale"])
        result.update(urgent=True, crossing="2028-03-04", outlook_crossing="")
        self.assertIn("Review now", transition(self.old, self.policy, result)["notice"])
