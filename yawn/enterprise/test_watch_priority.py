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

    def test_agreement_does_not_imply_a_larger_projected_bill(self):
        first = self.step(urgent=True, outlook_exact="99", outlook_band=9,
                          outlook_risk=False, projected_exact="108", risk_band=10)
        self.assertTrue(first["notice"])
        self.old["acknowledged"] = True
        second = self.step(urgent=True, outlook_exact="101", outlook_band=10,
                           projected_exact="103", risk_band=10)
        self.assertIn("Outlook over budget", second["notice"])
        self.assertFalse(second["acknowledged"])
        self.assertEqual(second["outlook_mark"], 10)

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


class EscalationReplay(TestCase):
    def test_convergence_then_acknowledgement_cannot_hide_material_increase(self):
        from datetime import date, timedelta
        from .watch_math import evaluate
        policy = dict(scope="Lab", start="2026-01-01", end="2026-01-16", limit="251",
                      threshold=95, rate="", kind="USD", freshness=0, paused=False)
        old = dict(policy={}, result={}, acknowledged=False, active=False, peak=0)
        start = date.fromisoformat(policy["start"])
        rows = [[str(start+timedelta(days=i)), str(n)]
                for i, n in enumerate([50, 60, 10, 10, 10, 10, 10, 12, 34, 31])]
        sent = []
        for n in range(7, 11):
            result = evaluate(policy, rows[:n], start + timedelta(days=n))
            state = transition(old, policy, result)
            if state["notice"]:
                sent.append(n)
            old = dict(state, policy=policy, result=result)
            if n == 9:
                old.update(acknowledged=True, notice="", delivery="")
        self.assertEqual(sent, [7, 8, 10])
        self.assertFalse(state["acknowledged"])
        self.assertIn("three 10%", state["rationale"])
