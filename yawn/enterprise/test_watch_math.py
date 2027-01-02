"""Independent financial acceptance cases. No database or live provider required."""
from datetime import date, timedelta
from unittest import TestCase

from .watch_math import evaluate, scenario


class Monitoring(TestCase):
    def setUp(self):
        self.start = date(2024, 2, 27)
        self.policy = dict(start="2024-02-27", end="2024-03-02", kind="USD", limit="100",
                           scope="Lab", rate="", paused=False, threshold=75, freshness=0)

    def check(self, amounts, **changes):
        rows = [[(self.start + timedelta(days=i)).isoformat(), str(v)] for i, v in enumerate(amounts)]
        return evaluate(self.policy | changes, rows, self.start + timedelta(days=len(rows)))

    def test_stale_evidence_retains_recorded_breach(self):
        policy, rows, today = scenario(1)
        actual = evaluate(policy | {"limit": "80000"}, rows, today + timedelta(days=1))
        self.assertEqual(actual["status"], "stale")
        self.assertTrue(actual["reached"])
        self.assertEqual(actual["crossing"], "2026-04-14")
        self.assertIn("$7,500", actual["headline"])
        self.assertFalse(actual["projected"])

    def test_enterprise_fixture(self):
        expected = [
            ("watch", "$31,500", "$135,000", ""),
            ("projected", "$87,500", "$215,500", "2026-04-26"),
            ("watch", "$122,500", "$167,500", ""),
            ("closed", "$167,500", "", ""),
        ]
        for i, row in enumerate(expected):
            result = evaluate(*scenario(i))
            self.assertEqual(tuple(result[k] for k in ("status", "used", "projected", "crossing")), row)
        forecast = evaluate(*scenario(1))
        self.assertEqual(forecast["cost"], "$35,500")
        self.assertEqual(forecast["sustainable"], "$5,781.25")
        self.assertEqual(forecast["remaining"], "$92,500")
        self.assertEqual(forecast["wait_cost"], "$15,531.25")

    def test_threshold_equality_is_distinct_from_overage(self):
        for value, status in [("74.99", "watch"), ("75", "threshold"), ("75.01", "threshold")]:
            self.assertEqual(self.check([value, 0, 0, 0])["status"], status)
        self.assertEqual(self.check([100], threshold=100)["status"], "threshold")
        self.assertEqual(self.check(["100.01"], threshold=100)["status"], "over")
        self.assertEqual(self.check([20, 20, 20])["crossing"], "")
        self.assertEqual(self.check([25, 25, 25])["crossing"], "2024-03-02")
        self.assertEqual(self.check([25, 25, 25, 25])["sustainable"], "$0")
        self.assertEqual(self.check([25, 25, 26, 25])["sustainable"], "")
        self.assertEqual(self.check([25, 25, 26, 25])["crossing"], "2024-03-01")
        self.assertEqual(self.check([25, 25, 26, 25, 0])["status"], "closed")

    def test_fractional_credit_rate_and_unpriced_pool(self):
        result = self.check([21, 21, 21], kind="credits", rate="0.025")
        self.assertEqual(result["cost"], "$0.12")  # 5 excess × 0.025, half to even
        self.assertEqual(self.check([21]*3, kind="credits")["cost"], "")
        self.assertEqual(self.check([21]*3, kind="credits", rate="0.000000001")["cost"], "<$0.01")
        self.assertEqual(self.check([0]*3)["projected"], "$0")
        self.assertEqual(self.check(["999999999999.99"]*3)["used"], "$2,999,999,999,999.97")

    def test_visible_thresholds_and_delayed_usage(self):
        for amount, shown in (("7499.99", "<75%"), ("7500", "75%"), ("7500.01", ">75%")):
            result = self.check([amount], limit="10000")
            self.assertEqual(result["utilized"], shown)
        policy, rows, today = scenario(1)
        delayed = evaluate(policy | dict(freshness=7, limit="88000"), rows, today+timedelta(days=3))
        self.assertEqual(delayed["lead_days"], "0")
        self.assertFalse(delayed["sustainable"] or delayed["deadline"])
        self.assertIn("3 unobserved", delayed["detail"])
        self.assertEqual(evaluate(policy | dict(freshness=7), rows, date(2026, 5, 1))["status"], "stale")

    def test_complete_days_only(self):
        policy, rows, today = scenario(1)
        for items in [rows[1:], rows + [rows[-1]], rows[::-1], rows + [[today.isoformat(), "0"]],
                      [["2026-04-01", "1.001"]], [["2026-04-01", "NaN"]]]:
            with self.assertRaises(ValueError):
                evaluate(policy, items, today)
        for change in [dict(limit="0"), dict(kind="EUR"), dict(rate="1"), dict(threshold=101),
                       dict(limit="1e99"), dict(scope=""), dict(start="2024-02-30")]:
            with self.assertRaises(ValueError):
                self.check([], **change)
        for items, status in [(rows[:-1], "stale"), ([], "missing")]:
            held = evaluate(policy, items, today)
            self.assertEqual(held["status"], status)
            self.assertFalse(held["projected"] or held["crossing"] or held["cost"])
        self.assertEqual(self.check([1, 2])["status"], "missing")
        self.assertEqual(self.check([1, 2, 3], paused=True)["status"], "paused")


def chronological_panel():
    """Fixed demand paths in whole USD. Use only prefixes for model evaluation.

    The exact oracle compares weighted integer totals, without forecast or
    formatting helpers. Actual closes never enter the decision under test.
    """
    profiles = {
        "stable": [5500] * 30,
        "constant over": [6700] * 30,
        "hits exactly": [6000] * 30,
        "ramp": [4200 + 150*i for i in range(30)],
        "launch": [4500]*9 + [8200]*21,
        "short spike": [4500]*10 + [14500]*3 + [4600]*17,
        "weekends": [7500]*5 + [1200]*2,
        "monthly peak": [3800]*24 + [18000]*6,
        "compounding demand": [3200 + 11*i*i for i in range(30)],
        "shutdown": [7300]*16 + [1700]*14,
        "temporary pause": [7600]*10 + [0]*5 + [8100]*15,
        "halt after breach": [22000]*9 + [0]*21,
    }
    profiles["weekends"] = (profiles["weekends"]*5)[:30]
    policy = dict(start="2026-06-01", end="2026-06-30", kind="USD", limit="180000",
                  scope="Production", rate="", threshold=90, freshness=0, paused=False)
    for label, values in profiles.items():
        for cutoff in [7, 14, 21]:
            rows = [[f"2026-06-{day:02d}", str(values[day-1])] for day in range(1, cutoff+1)]
            inputs = (policy, rows, date(2026, 6, cutoff+1))
            yield label, values, cutoff, inputs


class Replay(TestCase):
    def test_chronological_prefixes(self):
        for label, path, cutoff, inputs in chronological_panel():
            with self.subTest(profile=label, cutoff=cutoff):
                result = evaluate(*inputs)
                self.assertEqual(result, evaluate(*inputs))
                prefix = path[:cutoff]
                prior = sum(prefix)
                recent = sum(prefix[-7:])
                expected = 7*prior + (30-cutoff)*recent
                # Compare via integer cross multiplication, without rounding.
                n, _, d = result["projected_exact"].partition("/")
                self.assertEqual(7*int(n), expected*int(d or 1))
                self.assertEqual(result["reached"], prior >= 162000)
                self.assertEqual(result["projected_risk"], prior <= 180000 and expected > 1260000)
                first = next((day for day in range(1, 31)
                              if (sum(prefix[:day])*7 + max(day-cutoff, 0)*recent) > 1260000), None)
                self.assertEqual(result["crossing"], f"2026-06-{first:02d}" if first else "")


if __name__ == "__main__":
    # python -m enterprise.test_watch_math · diagnostics, not accuracy targets
    from fractions import Fraction
    from statistics import mean
    for method in ["trailing seven days", "cycle average"]:
        errors, lead = [], []
        misses = false_alarms = 0
        for label, path, cutoff, inputs in chronological_panel():
            observed = sum(path[:cutoff])
            if observed > 180000:
                continue  # Already breached. No remaining primary warning opportunity.
            forecast = (Fraction(evaluate(*inputs)["projected_exact"]) if method == "trailing seven days"
                        else Fraction(observed*30, cutoff))
            actual = sum(path)
            errors.append(forecast - actual)
            if actual > 180000 and forecast <= 180000:
                misses += 1
            elif forecast > 180000 and actual <= 180000:
                false_alarms += 1
            elif actual > 180000:
                crossing = next(day for day in range(cutoff+1, 31) if sum(path[:day]) > 180000)
                lead.append(crossing-cutoff-1)
        print(method, dict(n=len(errors), mean_error_usd=round(mean(errors)),
                           mean_absolute_error_usd=round(mean(map(abs, errors))),
                           true_warnings=len(lead), missed=misses, false_alarms=false_alarms,
                           mean_days_early=round(mean(lead), 1)))
