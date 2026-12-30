"""Revision arithmetic on independent known totals. Forecast data stay unchanged."""
from datetime import timedelta
from unittest import TestCase
from unittest.mock import patch

from . import forecast_change, watch_math


class ForecastChange(TestCase):
    def setUp(self):
        policy, self.rows, self.today = watch_math.scenario(1)
        self.policy = dict(policy, limit="240000")
        self.rows[0][1] = "4123.08"
        self.old = self.issue(1)
        self.rows[0][1] = "4123.07"
        self.new = self.issue(2)
        self.fresh = dict(status="current", current=True, cutoff="2026-04-14")

    def issue(self, version, policy=None, today=None):
        policy = policy or self.policy
        rows = [row[:] for row in self.rows]
        return dict(policy=policy, rows=rows, version=version, action="import",
                    result=watch_math.evaluate(policy, rows, today or self.today))

    def compare(self, new=None, old=None, fresh=None):
        current = new or self.new
        with patch("enterprise.watch_math.evaluate", side_effect=AssertionError("refit")):
            return forecast_change.compare(dict(current, history=[current, old or self.old]),
                                           fresh or self.fresh)

    def test_correction_at_the_threshold(self):
        result = self.compare()
        self.assertEqual((result["previous"], result["current"], result["recent"]),
                         ("$215,123.08", "$264,230.85", "$215,123.07"))
        self.assertEqual(result["parts"], [("Corrections to recorded days", "−$0.01"),
                                           ("Change of method vs recent pace", "+$49,107.78")])
        self.assertEqual(result["delta"], "+$49,107.77")
        self.assertIn("six times", result["rule"])
        self.assertIn("8 Apr", result["question"])
        self.assertIn("unchanged pace of $8,000", result["explanation"])
        reverse = self.compare(self.old, self.new)
        self.assertEqual(reverse["delta"], "−$49,107.77")
        self.assertEqual(reverse["parts"][-1][-1], "−$49,107.78")

    def test_acknowledging_does_not_erase_the_correction(self):
        ack = dict(self.new, action="ack", version=3)
        state = dict(ack, history=[ack, self.new, self.old])
        result = forecast_change.compare(state, self.fresh)
        self.assertEqual((result["before"], result["after"]), (1, 2))

    def test_do_not_cross_bad_history_or_terms(self):
        for edits in (dict(limit="500"), dict(scope="Elsewhere"), dict(start="2026-03-31"),
                      dict(kind="credits"), dict(paused=True)):
            self.assertIsNone(self.compare(old=dict(self.old, policy=self.policy | edits)))
        for old in (dict(self.old, native="changed"), dict(self.old, result={}),
                    dict(self.old, result=self.old["result"] | {"delayed": True}),
                    dict(self.old, rows=self.old["rows"][1:])):
            self.assertIsNone(self.compare(old=old))
        for key, value in (("status", "stale"), ("current", False), ("cutoff", "2026-04-15")):
            self.assertIsNone(self.compare(fresh=self.fresh | {key: value}))

    def test_schedule_not_attributed_to_method(self):
        plan = {"2026-04-18": {"label": "Optional run", "type": "Workload", "amount": "20000"}}
        self.rows[0][1] = "4123.08"
        current = self.issue(2, self.policy | {"plans": plan})
        result = self.compare(current)
        self.assertFalse(result["switched"])
        self.assertEqual(result["parts"], [("Effect of scheduled minimums", "+$12,000")])

    def test_new_days_offset_horizon_without_becoming_a_correction(self):
        self.rows[0][1] = "4122.08"
        self.rows[1][1] = "4501"
        self.rows += [["2026-04-15", "8000"]]
        current = self.issue(2, today=self.today + timedelta(days=1))
        result = self.compare(current, fresh=self.fresh | {"cutoff": "2026-04-15"})
        self.assertEqual(result["changed"], "$0")
        self.assertIn(("Newly recorded days", "+$8,000"), result["parts"])
        self.assertIn(("Remaining activity at recent pace", "−$8,000"), result["parts"])

    def test_credit_precision_never_becomes_usd(self):
        policy = self.policy | {"kind": "credits"}
        a = self.issue(1, policy)
        self.rows[1][1] = "4500.000001"
        result = self.compare(self.issue(2, policy), a)
        self.assertEqual(result["changed"], "+0.000001 credits")
        self.assertNotIn("$", " ".join(forecast_change.lines(result)))
