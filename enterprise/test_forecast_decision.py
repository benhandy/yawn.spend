"""Decision copy must follow exact, comparable, complete-day projections."""
from datetime import date
from unittest import TestCase

from . import forecast_evidence, watch_math


def sample(values, limit, kind="USD", **terms):
    policy = dict(start="2026-04-01", end="2026-04-30", kind=kind, limit=str(limit),
                  rate="", threshold=95, freshness=0, scope="Test", paused=False) | terms
    rows = [[f"2026-04-{i:02}", str(v)] for i, v in enumerate(values, 1)]
    result = watch_math.evaluate(policy, rows, date(2026, 4, len(rows)+1))
    return dict(policy=policy, rows=rows, result=result)


def decide(*args, **kwargs):
    state = sample(*args, **kwargs)
    return forecast_evidence.decision(state["policy"], state["result"])


class Decisions(TestCase):
    def test_split_both_directions(self):
        # 55,500 recorded. Last three days at 8,000, last seven at 6,000.
        up = decide([4500]*7+[8000]*3, 180000)
        self.assertEqual((up["state"], up["selected"], up["recent"]),
                         ("split", "$35,500 over", "$4,500 left"))
        self.assertIn("3 days", up["label"])
        down = decide([10]*5+[100, 10], 500)
        self.assertEqual((down["state"], down["selected"], down["recent"]),
                         ("split", "$110 left", "$185.71 over"))
        self.assertIn("spike", down["why"])

    def test_when_a_notice_is_due_it_includes_both_sides(self):
        from .watch_priority import transition
        case = sample(range(1, 11), 300)
        old = dict(result={}, active=False, acknowledged=False, peak=0, policy={})
        issued = transition(old, case["policy"], case["result"])
        self.assertIn("Forecasts disagree.", issued["notice"])
        self.assertIn("$165 over", issued["notice"])
        self.assertIn("$105 left", issued["notice"])
        self.assertFalse(transition(issued | case, case["policy"], case["result"])["notice"])

    def test_no_false_consensus_or_false_bounds(self):
        same = decide([10]*7, 250)
        self.assertEqual(same["state"], "over")
        self.assertFalse(same["distinct"])
        self.assertNotIn("Both", same["title"])
        self.assertEqual(decide([10]*3, 310)["state"], "sensitive")
        self.assertEqual(decide([10]*3, 300)["state"], "edge")
        self.assertEqual(decide([10]*7, 900)["state"], "fits")
        self.assertEqual(decide([10]*3, 29), {})
        self.assertEqual(decide([2], 29), {})

    def test_schedule_is_a_floor_not_an_extra_charge(self):
        plan = {"2026-04-20": dict(type="Workload", amount="60", label="Batch")}
        choice = decide([10]*7, 320, plans=plan)
        self.assertEqual((choice["state"], choice["selected"], choice["recent"]),
                         ("split", "$30 over", "$20 left"))
        self.assertIn("$50", choice["schedule"])
        self.assertIn("minimum", decide([10]*7, 100, plans=plan)["title"].lower())
        plan["2026-04-20"]["amount"] = "5"
        self.assertEqual(decide([10]*7, 320, plans=plan)["schedule"], "")
        self.assertEqual(decide([10]*7, 320, plans=plan)["recent"], "$20 left")

    def test_do_not_round_an_overage_away(self):
        # One microcredit in seven days, then 23/7 microcredits. Exact close 30/7.
        choice = decide([0]*6+["0.000001"], "0.000004", "credits")
        self.assertEqual(choice["recent"], "<0.000001 credits over")
        self.assertNotIn("$", choice["summary"])

    def test_only_current_evidence_can_support_a_decision(self):
        state = sample([10]*7, 300)
        for status in ("delayed", "stale", "clock", "review", "held", "paused", "retry", "closed"):
            self.assertFalse(forecast_evidence.describe(state, dict(status=status, cutoff="2026-04-07")))
        self.assertEqual(decide([10]*3, 300, paused=True), {})


class DelayedCommitment(TestCase):
    def test_a_missing_day_does_not_clear_a_planned_overrun(self):
        from .watch_priority import transition
        plans = {"2026-04-19": dict(type="Commitment", label="Batch", amount="120000")}
        snapshot = sample([5000]*15, 185000, freshness=1, plans=plans)
        policy = snapshot["policy"]
        self.assertEqual(snapshot["result"]["plan_shortfall"], "$10,000")
        old = dict(result={}, active=False, acknowledged=False, peak=0, policy={})
        prior = transition(old, policy, snapshot["result"]) | snapshot
        self.assertTrue(prior["notice"])
        delayed = watch_math.evaluate(policy, prior["rows"], date(2026, 4, 17))
        self.assertEqual(delayed["outlook_exact"], "150000")
        self.assertFalse(delayed.get("planned"))
        update = transition(prior, policy, delayed)
        self.assertNotIn("On track", update["notice"])
        self.assertIn("excluded", update["notice"])
        self.assertNotIn("cleared", update["rationale"])
        self.assertFalse(transition(update | dict(policy=policy, result=delayed), policy, delayed)["notice"])
        self.assertFalse(forecast_evidence.decision(policy, delayed))
