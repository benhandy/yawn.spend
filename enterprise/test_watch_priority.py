"""Notification tests use arbitrary exact projections, independent of forecast fitting."""
from unittest import TestCase

from .watch_priority import transition


class Priority(TestCase):
    def setUp(self):
        self.policy = dict(limit="100", start="2026-01-01", threshold=90, rate="")
        self.old = dict(policy={}, result={}, acknowledged=False, active=False, peak=0)

    def step(self, corrected=False, **changes):
        result = dict(status="projected", through="2026-01-10", headline="Conditional",
                      method="Recent average · v1", outlook_exact="115", projected_exact="115",
                      outlook_risk=True, projected_risk=True, risk_band=11, outlook_band=11,
                      reached=False, exhausted=False, urgent=False) | changes
        state = transition(self.old, self.policy, result, corrected)
        self.old = dict(state, policy=self.policy.copy(), result=result)
        return state

    def test_weak_forecasts_visible_new_signal_reopens_acknowledgement(self):
        for change in (dict(through="2026-01-09"), dict(outlook_exact="11499999/100000")):
            state = self.step(**change)
            self.assertTrue(state["active"])
            self.assertFalse(state["notice"] or state["actionable"])
            self.assertEqual(state["priority"], "Watch")
            self.old["acknowledged"] = True
        strong = self.step()
        self.assertTrue(strong["actionable"] and strong["notice"])
        self.assertFalse(strong["acknowledged"])
        self.old["acknowledged"] = True
        self.assertTrue(self.step()["acknowledged"])

    def test_actual_changes_and_first_urgency_override_short_history(self):
        early = dict(through="2026-01-03")
        self.assertFalse(self.step(**early)["notice"])
        self.assertIn("Review now", self.step(**early, urgent=True)["notice"])
        self.assertTrue(self.step(**early, reached=True)["notice"])
        self.assertTrue(self.step(**early, reached=True, exhausted=True)["notice"])
        self.assertTrue(self.step(**early, status="over", reached=True, exhausted=True)["notice"])

    def test_gradual_escalation_accumulates_across_dips(self):
        self.assertTrue(self.step()["notice"])
        self.assertFalse(self.step(risk_band=12)["notice"])
        self.assertFalse(self.step(risk_band=13)["notice"])
        self.step(status="watch", risk_band=8, outlook_band=8, outlook_risk=False, projected_risk=False)
        self.assertFalse(self.step(risk_band=13)["notice"])
        self.assertTrue(self.step(risk_band=14)["notice"])
        self.assertFalse(self.step(risk_band=14)["notice"])

    def test_corrections_holds_and_terms_remain_material(self):
        self.assertTrue(self.step(corrected=True, through="2026-01-04")["notice"])
        self.policy["threshold"] = 85
        self.assertTrue(self.step(through="2026-01-04")["notice"])
        stale = dict(status="stale", risk_band=10, reached=True, exhausted=True)
        self.assertTrue(self.step(**stale)["notice"])
        self.assertFalse(self.step(**stale)["notice"])
        self.assertTrue(self.step(**stale, crossing="2026-01-10")["notice"])
