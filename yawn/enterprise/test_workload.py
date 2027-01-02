from datetime import date, timedelta
from fractions import Fraction
from unittest import TestCase

from . import watch_math, workload


class Batch(TestCase):
    def setUp(self):
        self.today = date(2026, 1, 8)
        self.rows = [[f"2026-01-{i:02d}", str(v)]
                     for i, v in enumerate([10, 10, 10, 10, 10, 10, 70], 1)]
        self.item = dict(day="2026-01-07", amount="60", recorded="70", status="finished",
                         reference="Build", as_of="2026-01-08", next="", basis="owner")
        self.policy = dict(limit="210", threshold=95, rate="", kind="USD", start="2026-01-01",
                           end="2026-01-14", scope="Compute", paused=False, freshness=0)

    def run_case(self, **changes):
        result = watch_math.evaluate(self.policy, self.rows, self.today)
        return workload.scenario(self.policy | dict(workload=self.item | changes), self.rows, result, self.today)

    def test_retains_observed_spike_and_reserves_one_rerun(self):
        self.assertEqual(self.run_case()["exact"], "200")
        self.assertEqual(self.run_case(amount="50")["impact"], "exactly on budget")
        repeat = self.run_case(status="recurring", next="2026-01-10")
        self.assertEqual((repeat["exact"], repeat["crossing"]), ("260", "2026-01-10"))
        self.policy["plans"] = {"2026-01-10": dict(label="Batch", type="Workload", amount="75")}
        self.assertEqual(self.run_case(status="recurring", next="2026-01-10")["exact"], "265")
        self.assertEqual(self.run_case()["exact"], "265")

    def test_no_implicit_attribution(self):
        for change in [dict(status="unknown"), dict(amount="71"), dict(amount="0"),
                       dict(amount="60.001"), dict(day="2026-01-08"), dict(recorded="69"),
                       dict(as_of="2026-01-09"), dict(status="recurring"), dict(next="2026-01-09")]:
            self.assertFalse(self.run_case(**change))
        self.today += timedelta(days=1)
        self.assertFalse(self.run_case())
        self.rows.append(["2026-01-08", "70"])
        self.assertFalse(self.run_case())

    def test_credits_keep_full_precision(self):
        self.policy.update(kind="credits")
        self.assertEqual(Fraction(self.run_case(amount="59.999999")["exact"]), Fraction(200000001, 10**6))

    def test_capture_native_amount_from_bound_line_only(self):
        state = dict(policy=self.policy, rows=self.rows, result=watch_math.evaluate(
            self.policy, self.rows, self.today), version=3, native="digest")
        payload = dict(status="finished", reference="Run", amount="999", line="7", confirm=True)
        report = dict(digest="digest", rows=self.rows, lines=[
            dict(number=7, ref="source", amount="60.0000", start="2026-01-07T00:00:00Z"),
            dict(number=8, ref="part", amount="0.0001", start="2026-01-07T00:00:00Z")])
        item = workload.capture(state, payload, self.today, report)
        self.assertEqual((item["amount"], item["basis"], item["revision"]), ("60.00", "record", 3))
        with self.assertRaises(ValueError):
            workload.capture(state, payload | dict(line="8"), self.today, report)
        with self.assertRaises(ValueError):
            workload.capture(state, payload, self.today, report | dict(digest="stale"))
        workload.update(state, item, self.today)
        self.assertEqual(state["what_if"]["exact"], "200")
        state["native"] = "changed"
        workload.update(state, item, self.today)
        self.assertNotIn("what_if", state)
        self.assertIn("hold", state["work"])
        state["native"] = "digest"
        workload.update(state, state["work"], self.today)
        self.assertNotIn("what_if", state)

    def test_switching_sources_retires_an_assumption_even_with_identical_amounts(self):
        state = dict(policy=self.policy, rows=self.rows, result=watch_math.evaluate(
            self.policy, self.rows, self.today), version=3, provenance=dict(kind="csv", source="one"))
        item = workload.capture(state, self.item | dict(confirm=True), self.today)
        workload.update(state, item, self.today)
        self.assertTrue(state["what_if"])
        for source in ({"kind": "csv", "source": "two"}, None):
            state["provenance"] = source
            workload.update(state, item, self.today)
            self.assertIn("hold", state["work"])
            self.assertNotIn("what_if", state)

    def test_correction_is_sticky_and_elapsed_runs_do_not_move_forward(self):
        state = dict(policy=self.policy, rows=self.rows, result=watch_math.evaluate(
            self.policy, self.rows, self.today), version=3)
        item = workload.capture(state, self.item | dict(confirm=True), self.today)
        workload.update(state, item, self.today, corrected=True)
        workload.update(state, state["work"], self.today)
        self.assertNotIn("what_if", state)
        rerun = item | dict(status="recurring", next=str(self.today))
        self.rows.append([str(self.today), "10"])
        workload.update(state, rerun, self.today + timedelta(days=1))
        self.assertIn("expected date", state["work"]["hold"])
