"""Independent path checks in whole units, including pricing and cutoff boundaries."""
from datetime import date, timedelta
from fractions import Fraction
from itertools import accumulate
import json
from unittest import TestCase

from .watch_math import evaluate, paths


class Outlook(TestCase):
    start = date(2024, 2, 23)

    def inputs(self, values, days=30, limit=400, lag=0, **policy):
        rows = [[str(self.start + timedelta(days=i)), str(v)] for i, v in enumerate(values)]
        cfg = dict(start=str(self.start), end=str(self.start + timedelta(days=days-1)),
                   scope="Lab", limit=str(limit), kind="USD", threshold=90, freshness=0)
        return cfg | policy, rows, self.start + timedelta(days=len(values) + lag)

    def check(self, values, **kwargs):
        inputs = self.inputs(values, **kwargs)
        result = evaluate(*inputs)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual(result, evaluate(*inputs))
        return result

    def test_trend_catches_crossing_missed_by_recent_window(self):
        result = self.check(range(1, 8))
        self.assertFalse(result["projected_risk"])
        self.assertTrue(result["outlook_risk"])
        self.assertEqual(result["status"], "projected")
        self.assertEqual(result["headline"], "Outlook · $465 at close, $65 over budget.")
        self.assertEqual(result["outlook_exact"], "465")
        self.assertEqual(result["outlook_excess"], "$65")
        self.assertEqual(result["outlook_crossing"], "2024-03-21")
        self.assertEqual(result["scenarios"][0]["path"], list(map(str, accumulate(range(1, 31))))[7:])

    def test_acceleration_cap_decline_floor_and_exact_equality(self):
        result = self.check([t*t for t in range(1, 8)], days=40)
        self.assertEqual(int(result["outlook_exact"]), sum(t*t for t in range(1, 36)) + 5*35*35)
        decline = self.check(range(8, 1, -1), limit=36)
        self.assertEqual(decline["outlook_exact"], "36")
        self.assertFalse(decline["outlook_crossing"])
        self.assertTrue(decline["projected_risk"])
        self.assertEqual(decline["status"], "projected")
        self.assertIn("Recent pace", decline["headline"])

    def test_weekly_and_zero_runs(self):
        week = [1, 1, 1, 1, 1, 0, 10]
        result = self.check(week*2, days=19, limit=34)
        self.assertEqual(result["outlook_exact"], "35")
        self.assertEqual(result["outlook_crossing"], "2024-03-12")
        self.assertTrue(result["method"].startswith("Weekly"))
        self.assertEqual(self.check([0]*7)["outlook_exact"], "0")
        self.assertEqual(self.check([1]*7+[0]*3)["outlook_exact"], "7")
        self.assertEqual(self.check([1]*7+[4]*3)["outlook_exact"], "99")
        self.assertEqual(self.check([1]*7+[10, 1])["outlook_exact"], "39")

    def test_credits_and_small_excess(self):
        result = self.check(["0.000001", "0", "0"], kind="credits", days=4, limit="0.000001")
        self.assertEqual(Fraction(result["outlook_exact"]), Fraction(1, 750000))
        self.assertTrue(result["urgent"])
        self.assertTrue(result["exhausted"])
        self.assertFalse(result["cost"])
        self.assertEqual(result["outlook_excess"], "<0.000001 credits")
        over = self.check([5]*7, limit=29)
        self.assertEqual(over["crossing"], "2024-02-28")
        self.assertFalse(over["outlook_risk"] or over["earliest"] or over["outlook_crossing"])

    def test_no_forecast_when_held_or_closed(self):
        for kwargs in [dict(paused=True), dict(lag=1), dict(days=7)]:
            result = self.check([1]*7, **kwargs)
            self.assertFalse(result["scenarios"] or result["outlook_exact"] or result["outlook_risk"])
        self.assertFalse(self.check([10], limit=9)["outlook_exact"])
        delayed = self.check([1]*7, lag=2, freshness=2)
        self.assertIn("2 unobserved", delayed["reason"])
        self.assertFalse(delayed["sustainable"])

    def test_alternative_range_excludes_non_crossers_from_dates(self):
        result = self.check([10]*7, limit=310)
        self.assertTrue(result["adverse_risk"])
        self.assertFalse(result["outlook_risk"])
        self.assertEqual(result["status"], "watch")
        self.assertEqual((result["lower"], result["upper"]), ("$277", "$323"))
        self.assertEqual(result["earliest"], result["latest"])
        self.assertEqual(result["earliest"], "2024-03-22")

    def test_long_cycles_regenerate_paths_without_storing_large_snapshots(self):
        policy, rows, today = self.inputs(range(1, 13), days=366)
        result = evaluate(policy, rows, today)
        self.assertTrue(all(not item["path"] for item in result["scenarios"]))
        for item, path in zip(result["scenarios"], paths(policy, rows), strict=True):
            self.assertEqual(item["exact"], path[-1])
            self.assertEqual(len(path), 354)
