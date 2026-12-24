"""Synthetic expectations calculated separately from the forecasting engine."""
from datetime import date
from fractions import Fraction
from unittest import TestCase

from . import forecast_evidence, intervention, watch_math


def snapshot(values, limit, kind="USD"):
    policy = dict(start="2026-04-01", end="2026-04-30", kind=kind, limit=str(limit),
                  rate="", threshold=95, freshness=0, scope="Test", paused=False)
    rows = [[f"2026-04-{i:02d}", str(v)] for i, v in enumerate(values, 1)]
    result = watch_math.evaluate(policy, rows, date(2026, 4, len(rows)+1))
    return dict(policy=policy, rows=rows, result=result), dict(status="current", cutoff=rows[-1][0])


class EvidenceTests(TestCase):
    def test_independent_panel(self):
        for values, limit, close, over, mae in (
            ([3, 4, 5], 150, 120, False, None),
            ([0, 0, 0, 4], 29, 30, True, "4"),
            ([1, 2, 3, 4, 5], 90, 90, False, "9/4"),
            ([9, 3, 6, 0, 6, 0], 121, 120, False, "41/10"),
            ([10]*5 + [130], 600, 900, True, "40"),
            ([8]*12, 240, 240, False, "0"),
        ):
            with self.subTest(values=values):
                state, coverage = snapshot(values, limit)
                result = state["result"]
                for key in ("outlook_exact", "projected_exact"):
                    self.assertEqual(Fraction(result[key]), close)
                self.assertEqual(result["status"] == "projected", over)
                sample = list(forecast_evidence.replay(state["rows"]))
                evidence = forecast_evidence.describe(state, coverage)
                self.assertEqual(len(evidence["checks"]), min(7, len(values)-3))
                if mae is None:
                    self.assertIn("fourth", evidence["error"])
                else:
                    self.assertEqual(sum(row[-1] for row in sample)/len(sample), Fraction(mae))

    def test_disagreement_names_the_crossing_path(self):
        for values, limit, path in ((range(1, 8), 200, "selected outlook"),
                                    ([10]*5 + [100, 10], 500, "recent pace")):
            state, coverage = snapshot(values, limit)
            evidence = forecast_evidence.describe(state, coverage)
            self.assertEqual(evidence["title"], "Estimates disagree")
            self.assertIn(path, evidence["detail"])
            plan = intervention.describe(state["policy"], state["result"], date(2026, 4, 8))
            self.assertIn(path, plan["detail"])

    def test_sensitivity_is_not_an_alert(self):
        state, coverage = snapshot([10]*3, 310)
        self.assertIn("$327", forecast_evidence.describe(state, coverage)["detail"])
        self.assertEqual(state["result"]["status"], "watch")

    def test_no_stale_or_paused_confidence(self):
        state, coverage = snapshot([10]*7, 200)
        for status in ("stale", "delayed", "closed", "missing"):
            self.assertFalse(forecast_evidence.describe(state, coverage | dict(status=status)))
        self.assertFalse(forecast_evidence.describe(state, coverage | dict(cutoff="2026-04-06")))
        state["policy"]["paused"] = True
        self.assertFalse(forecast_evidence.describe(state, coverage))

    def test_credit_precision_and_no_lookahead(self):
        first, last = [forecast_evidence.describe(*snapshot([0, 0, "0.000001", v], 1, "credits"))
                       for v in (0, "0.1")]
        self.assertEqual(first["checks"][0][:3], last["checks"][0][:3])
        self.assertIn("<0.000001 credits", first["error"])

    def test_equal_closes_can_take_different_paths(self):
        state, coverage = snapshot([1, 7, 4, 4, 4, 4, 4]*2, 100)
        evidence = forecast_evidence.describe(state, coverage)
        self.assertIn("same total on different paths", evidence["basis"])
        self.assertIn("same projection", forecast_evidence.describe(*snapshot([10]*3, 200))["basis"])
