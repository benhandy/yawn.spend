"""Independent totals and warning dates for the standalone Northstar exercise."""
import unittest

from .discovery import CASES, render, replay


class Discovery(unittest.TestCase):
    def test_reconciled_totals_and_early_decisions(self):
        for name, total in zip(("Growth", "Steady", "Late surge", "Short spike", "Hard cap"),
                               (215500, 165000, 244200, 154700, 180000), strict=True):
            rows = CASES[name]
            self.assertEqual(len(rows), 30)
            self.assertEqual(sum(rows), total)
        events = replay(CASES["Growth"], 0)
        self.assertEqual(events["risk"]["day"], 10)
        self.assertEqual(events["action"]["day"], 13)
        self.assertEqual(events["action"]["used"], "$79,500")
        self.assertEqual(replay(CASES["Short spike"], 0)["action"], events["action"])
        self.assertNotIn("risk", replay(CASES["Late surge"], 0))
        self.assertNotIn("action", replay(CASES["Steady"], 0))

    def test_delayed_export_has_no_invented_lead(self):
        for rows in CASES.values():
            for lag in (1, 2, 3, 7):
                self.assertEqual(set(replay(rows, lag)), {"hold"})

    def test_single_file_without_connections(self):
        page = render()
        self.assertIn(b"default-src 'none'", page)
        self.assertNotIn(b"https://", page)
        self.assertNotIn(b"http://", page)
        self.assertNotIn(b'type="file"', page)
