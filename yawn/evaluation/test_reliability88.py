"""Clock and budget boundaries independent of the frozen panel digest."""
import unittest

from evaluation.reliability88.replay import breach, score, simulate, terms


class WarningBoundaries(unittest.TestCase):
    def test_lead_uses_calendar_dates_and_first_strict_crossing(self):
        self.assertIsNone(breach([50, 50, 0], 100))
        self.assertEqual(breach([101], 100), 0)
        self.assertEqual(score(0, [1]), "late")
        self.assertEqual(score(None, [1]), "investigate")
        self.assertEqual(score(None, []), "quiet")
        self.assertEqual(score(15, []), "absent")
        for day, result in [(12, "advance"), (13, "short"), (15, "same"), (16, "late")]:
            self.assertEqual(score(15, [day, 20]), result)

    def test_no_backfill_of_a_missed_warning(self):
        # First available evidence is already over. No earlier daily notice
        # can be invented by replaying the intervening prefixes.
        events = list(simulate(terms(30000, 3), [(20, [2000]*20), (30, [2000]*30),
                                                (33, [1000]*30)]))
        self.assertEqual(events[20][1], "over")
        self.assertFalse(any(status == "projected" for _, status, _, _ in events))
        self.assertEqual(events[-1][:2], (33, "closed"))
        self.assertTrue(events[-1][-1])

    def test_late_revision_cannot_change_earlier_notifications(self):
        initial = [(i, [1200]*i) for i in range(1, 31)]
        policy = terms(30000, 3)
        original = list(simulate(policy, initial))
        revised = list(simulate(policy, initial + [(35, [900]*30)]))
        self.assertEqual(original, revised[:-1])
        self.assertTrue(any(s == "projected" and n for _, s, n, _ in original))
