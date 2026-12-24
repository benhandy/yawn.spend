from decimal import Decimal
from unittest import TestCase

from .agent_math import ASTER, calculate
from .agent_sensitivity import stress


def plan(**changes):
    inputs = ASTER | changes
    cases = {str(i): calculate(inputs, i)["scenario"] for i in range(-100, 101, 5)}
    return stress(inputs, cases), cases


class Sensitivity(TestCase):
    def test_each_volume_extends_the_new_mix_only_over_unobserved_days(self):
        risk, cases = plan()
        self.assertEqual(risk, dict(unit="75", capacity="7,360", highest="0"))
        for key, result in cases.items():
            balance = 552000
            for _ in range(12):
                balance -= 75 * (600 + int(key) * 6)
            self.assertEqual(result["stress_balance"], f"{abs(balance):,}")
            self.assertEqual(result["stress_total"], f"{1200000 - balance:,}")
            self.assertEqual(result["stress_direction"], "over" if balance < 0 else "left")
            self.assertEqual(result["stress_cost"], f"{max(0, -balance) * Decimal('.025'):,.2f}")
        self.assertEqual(cases["50"]["cost"], "2,400.00")
        self.assertEqual(cases["50"]["stress_cost"], "6,450.00")

    def test_exact_threshold_and_zero_vs_missing_rate(self):
        risk, cases = plan(allowance="1188000", price="")
        self.assertEqual(risk["highest"], "0")
        self.assertEqual(cases["0"]["stress_balance"], "0")
        self.assertIsNone(cases["5"]["stress_cost"])
        risk, cases = plan(allowance="1187999.999999", price="0")
        self.assertEqual(risk["highest"], "-5")
        self.assertEqual(cases["0"]["stress_balance"], "0.000001")
        self.assertEqual(cases["0"]["stress_cost"], "0.00")

    def test_already_over_and_fractional_assumptions(self):
        risk, cases = plan(allowance="600000")
        self.assertIsNone(risk["highest"])
        self.assertEqual(cases["-100"]["stress_cost"], "1,200.00")
        risk, cases = plan(allowance="1.1", used="1", completed="17", price="0.000000001")
        self.assertEqual(risk["unit"], "5/68")
        self.assertEqual(risk["capacity"], "1")
        self.assertEqual(cases["0"]["stress_total"], "11/6")
        self.assertEqual(cases["0"]["stress_cost"], "<0.01")

    def test_planning_recency_is_independent_of_save_date(self):
        from datetime import date
        from .agent_sensitivity import basis

        through = date(2028, 2, 29)
        end = date(2028, 3, 3)
        self.assertIn("Hypothetical", basis(through, end, through))
        self.assertIn("yesterday", basis(through, end, date(2028, 3, 1)))
        self.assertIn("1 later complete day", basis(through, end, date(2028, 3, 2)))
        self.assertIn("2 later complete days", basis(through, end, end))
        self.assertIn("Past cycle", basis(through, end, date(2028, 3, 4)))
