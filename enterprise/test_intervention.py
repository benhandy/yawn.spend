"""Response planning uses dates, with no assumption about intraday availability."""
from datetime import date, timedelta
from unittest import TestCase

from .intervention import describe
from .watch_math import evaluate
from .watch_priority import transition


class Intervention(TestCase):
    def setUp(self):
        self.policy = dict(start="2028-02-23", end="2028-03-10", scope="test", kind="USD",
                           threshold=90, limit="100", freshness=0)
        self.rows = [[f"2028-02-{day}", "10"] for day in (23, 24, 25)]
        self.empty = dict(result={}, policy={}, acknowledged=False, active=False, peak=0)
        self.today = date(2028, 2, 26)

    def test_calendar_includes_leap_day_weekend_and_urgent_floor(self):
        baseline = evaluate(self.policy, self.rows, self.today)
        self.assertFalse(transition(self.empty, self.policy, baseline)["actionable"])
        self.assertEqual(describe(self.policy, baseline, self.today)["deadline"], "2028-03-01")
        for days in range(15):
            policy = self.policy | dict(lead_days=days)
            result = evaluate(policy, self.rows, self.today)
            plan = describe(policy, result, self.today)
            self.assertEqual(plan["crossing"], "2028-03-04")
            self.assertEqual(plan["due"], days >= 7)
            self.assertEqual(result.pop("response_due", False), days >= 7)
            self.assertEqual(result, baseline)
        for bad in (-1, 15, True, None, "3", 1.5):
            with self.assertRaises(ValueError):
                evaluate(self.policy | dict(lead_days=bad), self.rows, self.today)
        urgent = self.policy | dict(limit="60", lead_days=0)
        state = transition(self.empty, urgent, evaluate(urgent, self.rows, self.today))
        self.assertTrue(state["urgent_seen"] and state["notice"])

    def test_due_once_then_escalate_on_urgent_even_if_acknowledged(self):
        policy = self.policy | dict(lead_days=7)
        result = evaluate(policy, self.rows, self.today)
        state = transition(self.empty, policy, result)
        self.assertTrue(state["actionable"] and state["notice"])
        self.assertIn("7 calendar days", state["rationale"])
        old = dict(state, policy=policy, result=result, acknowledged=True)
        self.assertFalse(transition(old, policy, result)["notice"])
        self.assertTrue(transition(old, policy, result | dict(urgent=True))["notice"])

    def test_earlier_primary_crossing_ignores_stress_path(self):
        result = dict(status="projected", outlook_crossing="2028-02-29",
                      crossing="2028-03-04", earliest="2028-02-28", through="2028-02-24")
        plan = describe(self.policy, result, self.today)
        self.assertEqual(plan["deadline"], str(self.today))
        self.assertIn("Refresh", plan["detail"])
        for status in ("paused", "missing", "closed", "stale", "over", "threshold", "watch"):
            plan = describe(self.policy, result | dict(status=status), self.today)
            self.assertFalse(plan["crossing"] or plan["deadline"] or plan["due"])

    def test_response_date_advances_within_lag_tolerance_then_withholds(self):
        policy = self.policy | dict(lead_days=6, freshness=1)
        initial = evaluate(policy, self.rows, self.today)
        state = transition(self.empty, policy, initial)
        self.assertFalse(state["actionable"])
        old = dict(state, policy=policy, result=initial)
        later = evaluate(policy, self.rows, date(2028, 2, 27))
        self.assertTrue(transition(old, policy, later)["notice"])
        late_day = date(2028, 2, 28)
        stale = evaluate(policy, self.rows, late_day)
        self.assertEqual(stale["status"], "stale")
        self.assertFalse(describe(policy, stale, late_day)["deadline"])

    def test_change_of_preference_alone_does_not_reopen_review(self):
        policy = self.policy | dict(lead_days=7)
        result = evaluate(policy, self.rows, self.today)
        old = dict(transition(self.empty, policy, result), policy=policy, result=result,
                   acknowledged=True)
        for lead in (0, 3, 14):
            revised = policy | dict(lead_days=lead)
            state = transition(old, revised, evaluate(revised, self.rows, self.today))
            self.assertTrue(state["acknowledged"] and state["actionable"])
            self.assertFalse(state["notice"])

    def test_early_ack_does_not_consume_later_response_or_urgent_notice(self):
        policy = self.policy | dict(limit="150", lead_days=7, threshold=100)
        old = self.empty
        for count in range(7, 14):
            rows = [[str(date(2028, 2, 23) + timedelta(days=i)), "10"] for i in range(count)]
            result = evaluate(policy, rows, date(2028, 2, 23) + timedelta(days=count))
            state = transition(old, policy, result)
            self.assertEqual(bool(state["notice"]), count in (7, 8, 12))
            if count == 8:
                self.assertIn("7 calendar days", state["rationale"])
                self.assertFalse(state["acknowledged"])
            if count == 12:
                self.assertIn("three days", state["rationale"])
            old = dict(state, result=result, policy=policy, acknowledged=True)
            self.assertFalse(transition(old, policy, result)["notice"])

    def test_note_or_ack_does_not_reset_a_moved_response_date(self):
        from .intervention import window

        result = dict(status="projected", outlook_crossing="2028-03-04", through="2028-02-25")
        event = dict(policy=self.policy, result=result, at="2028-02-26T12:00:00+00:00", action="import")
        earlier = dict(event, result=result | dict(outlook_crossing="2028-03-07"))
        history = [dict(event, action="ack"), dict(event, action="note"), event, earlier]
        state = dict(policy=self.policy, history=history)
        plan = describe(self.policy, result, self.today)
        movement = window(state, self.today, plan)
        self.assertEqual((movement["change"], movement["before"]), (-3, "2028-03-04"))
        for held in (dict(earlier, policy=self.policy | dict(limit="120")),
                     dict(earlier, result=result | dict(delayed=True)),
                     dict(earlier, policy=self.policy | dict(lead_days=7))):
            self.assertIsNone(window(dict(state, history=[event, held, earlier]), self.today, plan)["before"])
