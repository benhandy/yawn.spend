"""Hand-calculated daily floors and independent budget identities."""
from datetime import date
from fractions import Fraction
from unittest import TestCase

from . import commitments, watch_delay, watch_math, watch_report
from .watch_priority import transition


class Minimums(TestCase):
    def setUp(self):
        self.policy = dict(scope="Lab", limit="320", kind="USD", start="2028-04-01", end="2028-04-30",
                           threshold=95, freshness=0)
        self.today = date(2028, 4, 8)
        self.rows = [[f"2028-04-{i:02d}", "10"] for i in range(1, 8)]
        self.item = dict(day="2028-04-12", type="Workload", label="Run 04", amount="50", confirm=True)

    def add(self, **kwargs):
        return commitments.change(self.policy, self.item | kwargs, self.today, False)

    def test_daily_max_not_addition_and_alert(self):
        policy = self.add()
        result = watch_math.evaluate(policy, self.rows, self.today)
        self.assertEqual((result["used"], result["remaining"]), ("$70", "$250"))
        self.assertEqual((result["outlook"], result["projected"]), ("$340", "$300"))
        self.assertEqual((result["plan_lift"], result["sustainable"]), ("$40", "$9.09"))
        self.assertEqual(result["outlook_crossing"], "2028-04-29")
        self.assertTrue(result["plan_risk"])
        self.assertEqual(result["scenarios"][0]["path"][4], "160")
        self.assertEqual(result["scenarios"][1]["path"][4], "120")
        old = dict(result={}, policy={}, acknowledged=False, active=False, peak=0)
        state = transition(old, policy, result)
        self.assertIn("Scheduled spending", state["rationale"])
        self.assertFalse(transition(dict(state, result=result, policy=policy), policy, result)["notice"])
        timing = watch_delay.compare(policy, self.rows, self.today, "5")
        self.assertEqual((timing["now"], timing["later"], timing["difference"]), ("$230", "$260", "$30"))

    def test_distant_plan_only_watch_respects_longer_response_allowance(self):
        policy = self.add(day="2028-04-18")
        result = watch_math.evaluate(policy, self.rows, self.today)
        old = dict(result={}, policy={}, acknowledged=False, active=False, peak=0)
        self.assertEqual(transition(old, policy, result)["priority"], "Watch")
        self.assertTrue(transition(old, policy | dict(lead_days=10), result)["notice"])

    def test_lower_minimum_equality_and_unfunded(self):
        for minimum, total in (("3", "$300"), ("30", "$320")):
            result = watch_math.evaluate(self.add(amount=minimum), self.rows, self.today)
            self.assertEqual(result["outlook"], total)
            self.assertFalse(result["outlook_risk"])
        result = watch_math.evaluate(self.add(amount="251"), self.rows, self.today)
        self.assertFalse(result["sustainable"])
        self.assertIn("exceed", result["action"])

    def test_recorded_replaces_plan_even_on_correction(self):
        policy = self.add()
        for amount in ("0", "50", "51.01"):
            rows = self.rows + [[f"2028-04-{d:02d}", "10" if d < 12 else amount] for d in range(8, 13)]
            with_plan = watch_math.evaluate(policy, rows, date(2028, 4, 13))
            self.assertEqual(with_plan, watch_math.evaluate(self.policy, rows, date(2028, 4, 13)))

    def test_holds_and_cycle_boundaries(self):
        for data in (dict(confirm=False), dict(amount="0"), dict(amount="1.001"), dict(day="2028-05-01"),
                     dict(day="2028-04-08"), dict(label="=cmd"), dict(type="Payment")):
            with self.assertRaises(ValueError):
                self.add(**data)
        policy = self.add()
        with self.assertRaises(ValueError):
            commitments.change(policy, self.item, self.today, False)
        for day, terms in [(9, policy), (8, policy | dict(paused=True)), (9, policy | dict(freshness=1))]:
            result = watch_math.evaluate(terms, self.rows, date(2028, 4, day))
            self.assertFalse(result.get("planned"))
        self.assertFalse(watch_math.evaluate(policy, self.rows[:2], date(2028, 4, 3))["outlook"])

    def test_two_minimums_and_long_credit_cycle(self):
        self.policy.update(kind="credits", end="2028-12-31", limit="5000")
        policy = commitments.change(self.add(amount="50.000001"), self.item | dict(day="2028-04-14"),
                                    self.today, False)
        result = watch_math.evaluate(policy, self.rows, self.today)
        self.assertEqual(Fraction(result["outlook_exact"]), Fraction("2830.000001"))
        self.assertEqual(watch_math.paths(policy, self.rows, planned=True)[0][-1], "2830000001/1000000")
        self.assertTrue(watch_report.plot(policy, self.rows, result)["future"])

    def test_cap_is_maximal_in_minor_units(self):
        for balance in range(0, 42):
            for floors in ({1: 10, 3: 6}, {1: 13, 2: 7, 3: 5}, {2: 2}):
                cap = commitments.daily_target(Fraction(balance), 3, floors)
                feasible = [x for x in range(balance + 1)
                            if sum(max(x, floors.get(i, 0)) for i in (1, 2, 3)) <= balance]
                self.assertEqual(None if cap is None else int(cap), max(feasible, default=None))

    def test_unfunded_minimum_interrupts_even_when_usage_already_projects_over(self):
        from . import pace_review, forecast_evidence
        self.policy["limit"] = "290"
        policy = self.add(amount="300")
        today = date(2028, 4, 5)
        prior = watch_math.evaluate(self.policy, self.rows[:4], today)
        result = watch_math.evaluate(policy, self.rows[:4], today)
        self.assertEqual(result["plan_shortfall"], "$50")
        old = dict(result=prior, policy=self.policy, active=True, acknowledged=True, peak=10,
                   review_open=True)
        alert = transition(old, policy, result)
        self.assertTrue(alert["notice"])
        self.assertFalse(alert["acknowledged"])
        state = dict(policy=policy, result=result, rows=self.rows[:4])
        coverage = dict(status="current", cutoff=result["through"])
        self.assertIn("alone", alert["rationale"])
        self.assertIn("minimums", pace_review.explain(state, coverage)["message"])
        self.assertIn("do not fit", forecast_evidence.describe(state, coverage)["title"])

    def test_same_shortfall_survives_a_gap_without_replaying_the_notice(self):
        policy = self.add(amount="300")
        result = watch_math.evaluate(policy, self.rows, self.today)
        old = dict(result={}, policy={}, active=False, acknowledged=False, peak=0)
        first = transition(old, policy, result)
        stale = watch_math.evaluate(policy, self.rows, date(2028, 4, 9))
        gap = transition(dict(first, policy=policy, result=result), policy, stale)
        interrupted = dict(gap, policy=policy, result=stale)
        self.assertFalse(transition(interrupted, policy, result)["notice"])
        self.assertTrue(transition(interrupted, self.add(amount="301"), result)["notice"])

    def test_actual_breach_stays_primary_with_plans(self):
        self.policy["limit"] = "60"
        policy = self.add()
        result = watch_math.evaluate(policy, self.rows, self.today)
        self.assertEqual((result["status"], result["crossing"]), ("over", "2028-04-07"))
        self.assertEqual(result["outlook"], "$340")
        self.assertFalse(result["sustainable"])
