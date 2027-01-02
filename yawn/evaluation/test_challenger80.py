"""Small hand-computed examples, independent of any evaluation panel."""
from fractions import Fraction
from unittest import TestCase

from evaluation.challenger80 import NAMES, predict
from evaluation.diagnose80 import pair, stages


class ConditionalClose(TestCase):
    def test_contract(self):
        with self.assertRaises(ValueError):
            predict("unknown", (1, 1, 1), 7, 100, 1)
        for method in NAMES:
            for charges in ((1, None, 1), (1, -1, 1), (False, 1, 1), (1, 1, 1.0)):
                with self.assertRaises(ValueError):
                    predict(method, charges, 7, 100, 1)
            for n in (0, 1, 2, 7):
                self.assertEqual(predict(method, (0,) * n, 7, 100, 1), (None, False))
            self.assertEqual(predict(method, (0,) * 3, 7, 100, 1), (0, False))

    def test_cash_and_rate_are_separate(self):
        for method in NAMES:
            # One exceptional 1000-cent day is recorded in full. Only 20
            # contributes to the future rate, leaving 1020 + 4 * 40/3.
            close, review = predict(method, (10, 10, 1000), 7, 1100, 1)
            self.assertIsInstance(close, Fraction)
            self.assertEqual(close, Fraction(3220, 3))
            self.assertFalse(review)
            self.assertEqual(predict(method, (0, 100, 0), 7, 110, 1), (100, False))

    def test_margin_equality_and_calendar_urgency(self):
        for method in NAMES:
            self.assertEqual(predict(method, (10,) * 3, 10, 100, 9), (100, False))
            self.assertEqual(predict(method, (9, 9, 15), 10, 100, 0), (110, True))
            for lead, expected in ((5, False), (6, True)):
                self.assertEqual(predict(method, (9, 9, 13), 10, 100, lead),
                                 (Fraction(310, 3), expected))

    def test_level_and_decline(self):
        for method in ("level_shift", "trend_guard"):
            self.assertEqual(predict(method, (10, 10, 10, 20, 20), 10, 150, 0), (170, False))
            self.assertEqual(predict(method, (10, 10, 10, 20, 20), 10, 150, 4), (170, True))
            self.assertEqual(predict(method, (10, 10, 10, 0, 0), 10, 55, 0), (30, False))

    def test_block_change_is_bounded(self):
        charges = (10,) * 4 + (14,) * 4
        for left, rate in ((2, 16), (4, 18), (12, 18)):
            close, _ = predict("trend_guard", charges, 8 + left, 120, 0)
            self.assertEqual(close, 96 + rate * left)

    def test_scale_invariance(self):
        scale = 10**20
        for method in NAMES:
            values = (1, 9, 3, 7, 8, 7, 9, 10, 10)
            close, flag = predict(method, values, 28, 200, 3)
            self.assertEqual(predict(method, tuple(x * scale for x in values), 28, 200 * scale, 3),
                             (close * scale, flag))


class Diagnosis(TestCase):
    def test_pair_direction_and_strict_deadline(self):
        self.assertEqual(pair(True, False), "action_only")
        self.assertEqual(pair(False, True), "pace_only")
        case = dict(occurrence=[1, 2, 3], publication=[4, 5, 6], delivery=5, hours=1)
        first = dict(three=30, fresh=30, visible=40, action=50)
        for stop, result in ((30, "ingestion"), (50, "action"), (55, "delivery"),
                             (79, "investigation"), (97, "approval"), (115, "propagation"),
                             (116, "useful")):
            self.assertEqual(stages(case, stop, first), result)
