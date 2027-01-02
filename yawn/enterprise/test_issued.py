"""Independent synthetic April statements. Days in replacements are one-based."""
from datetime import datetime, timezone
from fractions import Fraction
from unittest.mock import patch

from . import watch
from .test_ops import Rehearsal


# First seven days, remaining days, amendments, issued outlook, then independent
# (close, absolute error, outlook classification) before and after correction.
PANEL = {
    "late-charge": (12, [9]*23, {28: 25}, 360, (291, 69, "false_alarm"), (307, 53, "hit")),
    "credit-to-limit": (12, [10]*23, {14: 3, 15: 3}, 360, (314, 46, "hit"), (300, 60, "false_alarm")),
    "one-over": (8, [11]*14 + [10]*9, {30: 11}, 240, (300, 60, "clear"), (301, 61, "miss")),
    "duplicate-removed": (8, [11]*22 + [15], {30: 0}, 240, (313, 73, "miss"), (298, 58, "clear")),
    "reallocated": (12, [10, 14]*11 + [12], {8: 4, 9: 20}, 360, (360, 0, "hit"), (360, 0, "hit")),
    "unchanged": (8, [6, 10, 9, 7]*5 + [5, 8, 11], {}, 240, (240, 0, "clear"), (240, 0, "clear")),
}


def rows(values):
    return [[f"2026-04-{i:02d}", str(v)] for i, v in enumerate(values, 1)]


class Issued(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("April")
        self.now = datetime(2026, 4, 8, 9, tzinfo=timezone.utc)
        self.policy = dict(start="2026-04-01", end="2026-04-30", kind="USD", limit="300",
                           interval=60, threshold=95, freshness=0, scope="Synthetic", rate="")
        self.version = 0

    def change(self, action, **data):
        state = watch.change(self.seat, self.version, action, data, now=self.now)
        self.version = state["version"]
        return state

    def review(self):
        with patch("enterprise.watch_math.evaluate", side_effect=AssertionError("forecast refitted")):
            return watch.read(self.seat, include_issued=True, history_limit=1)["issued"]

    def test_statement_panel(self):
        for name, (week, tail, corrections, outlook, initial, revised) in PANEL.items():
            with self.subTest(case=name):
                self.now = datetime(2026, 4, 8, 9, tzinfo=timezone.utc)
                self.change("save", **self.policy)
                values = [week]*7 + tail
                self.change("import", rows=rows(values[:7]))
                frozen = self.review()
                self.assertFalse(frozen["comparisons"])
                self.assertEqual(frozen["issues"][0]["outlook"], outlook)
                self.assertEqual(bool(frozen["notice"]), week == 12)
                self.now = datetime(2026, 5, 1, 9, tzinfo=timezone.utc)
                self.change("import", rows=rows(values))
                version = self.version
                self.now = self.now.replace(day=5)
                for day, value in corrections.items():
                    values[day-1] = value
                if corrections:
                    with self.assertRaises(ValueError):
                        self.change("import", rows=rows(values))
                    self.assertEqual(self.review()["comparisons"][0]["version"], version)
                self.change("import", rows=rows(values), corrected=True)
                review = self.review()
                self.assertEqual(review["issues"], frozen["issues"])
                self.assertEqual(review["notice"], frozen["notice"])
                results = review["comparisons"]
                self.assertEqual(len(results), 2 if corrections else 1)
                self.assertEqual(results[0]["version"], version)
                for result, expected in [(results[0], initial), (results[-1], revised)]:
                    score = result["scores"][0]
                    self.assertEqual((score["close"], score["error"], score["classification"]), expected)
                    self.assertEqual(result["changes"], len(corrections))
                if name == "late-charge":
                    self.assertIn("22 UTC calendar days earlier", results[-1]["timing"])
                self.change("archive")

    def test_revision_window_terms_and_late_crossing(self):
        self.change("save", **self.policy)
        self.change("import", rows=rows([12]*7))
        original = self.review()
        self.now = self.now.replace(day=9)
        self.change("import", rows=rows([5]*8), corrected=True)
        self.change("save", **(self.policy | dict(limit="600")))
        self.now = datetime(2026, 5, 1, 9, tzinfo=timezone.utc)
        self.change("import", rows=rows([5]*30))
        self.change("import", rows=rows([301]+[5]*29), corrected=True)
        revision = self.version
        for i in range(31):
            self.change("note", note=f"Follow-up {i}")
        review = self.review()
        self.assertEqual(review["comparisons"][-1]["version"], revision)
        self.assertEqual(review["issues"][0], original["issues"][0])
        self.assertEqual(review["issues"][-1]["limit"], 600)
        self.assertEqual(review["comparisons"][-1]["scores"][0]["classification"], "hit")
        self.assertEqual(review["comparisons"][-1]["scores"][1]["classification"], "clear")
        self.assertIn("7 UTC days later", review["comparisons"][-1]["timing"])
        score = review["comparisons"][-1]["scores"][0]
        # First seven days change from 84 to 331. Remaining 23 days cost 115 vs 276.
        self.assertEqual((score["revised_days"], score["correction"], score["remaining"]), (7, 247, -161))
        self.assertEqual(score["correction"] + score["remaining"], 446 - 360)
        self.change("import", rows=rows([5]*30), corrected=True)
        reverted = self.review()["comparisons"]
        self.assertEqual(reverted[-1]["version"], self.version)
        self.assertEqual(reverted[-1]["changes"], 0)
        self.change("archive")
        self.change("save", **self.policy)
        self.change("import", rows=rows([12]*30))
        self.assertFalse(self.review())

    def test_credit_precision_and_same_day_notice(self):
        self.change("save", **(self.policy | dict(kind="credits")))
        self.change("import", rows=rows([12]*7))
        self.now = datetime(2026, 5, 1, 9, tzinfo=timezone.utc)
        self.change("import", rows=rows([12]*7 + ["216.000001"] + [0]*22))
        close = self.review()["comparisons"][0]
        self.assertEqual(close["scores"][0]["error"], Fraction("59.999999"))
        self.assertIn("order unknown", close["timing"])

    def test_only_recent_pace_crosses_without_an_owner_interruption(self):
        self.now = self.now.replace(day=11)
        self.change("save", **(self.policy | dict(limit="220")))
        self.change("import", rows=rows([10]*7 + [5]*3))
        review = self.review()
        issue = review["issues"][0]
        self.assertEqual(issue["outlook"], 185)
        self.assertEqual(issue["path"], "recent pace")
        self.assertEqual(issue["crossing"], "2026-04-28")
        self.assertFalse(review["notice"])
        self.assertEqual(review["signal"]["version"], issue["version"])
        self.now = datetime(2026, 5, 1, 9, tzinfo=timezone.utc)
        self.change("import", rows=rows([10]*7 + [5]*3 + [8]*20))
        comparison = self.review()["comparisons"][0]
        self.assertEqual(comparison["scores"][0]["classification"], "miss")
        self.assertIn("projection 16 UTC calendar days earlier", comparison["signal_timing"])
        self.assertEqual(comparison["timing"], "")

    def test_zero_is_a_forecast_and_a_closed_only_import_is_not(self):
        from .watch_report import variance

        self.change("save", **self.policy)
        self.change("import", rows=rows([0]*7))
        self.now = datetime(2026, 5, 1, 9, tzinfo=timezone.utc)
        self.change("import", rows=rows([0]*7 + [1]*23))
        self.assertIn("$23 above", variance(watch.read(self.seat, include_issued=True)))
        self.change("archive")
        self.change("save", **self.policy)
        self.change("import", rows=rows([1]*30))
        self.assertFalse(variance(watch.read(self.seat, include_issued=True)))

    def test_delayed_projection_keeps_its_freshness_qualification(self):
        from .issued import describe

        self.change("save", **(self.policy | dict(freshness=2)))
        self.now = self.now.replace(day=9)
        self.change("import", rows=rows([12]*7))
        review = self.review()
        self.assertTrue(review["signal"]["delayed"])
        self.assertTrue(review["notice"]["delayed"])
        for _, lines in describe(review)["blocks"]:
            self.assertIn("reporting behind at issue", lines[0])
