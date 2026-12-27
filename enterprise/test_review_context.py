from unittest import TestCase

from .review_context import adjacent_close, latest_correction


class Context(TestCase):
    def setUp(self):
        self.p = dict(scope="Cedar", kind="USD", synthetic=False, start="2028-03-01", end="2028-03-30")
        self.last = dict(policy=dict(self.p, start="2028-01-31", end="2028-02-29"),
                         result={"status": "closed"}, note="Ask workload owner")

    def test_exact_previous_scope_including_leap_day(self):
        p = self.p
        self.assertEqual(adjacent_close(dict(policy=p, history=[self.last])), self.last)
        for key, value in (("scope", "Birch"), ("kind", "credits"), ("synthetic", True),
                           ("start", "2028-03-02"), ("start", "0001-01-01")):
            self.assertIsNone(adjacent_close(dict(policy=p | {key: value}, history=[self.last])))
        partial = self.last | {"result": {"status": "stale"}}
        self.assertIsNone(adjacent_close(dict(policy=p, history=[partial, self.last])))

    def test_corrections_exclude_new_days_and_formatting(self):
        a = dict(action="import", policy=self.p, version=3, rows=[["01","50"],["02","60"]])
        b = dict(a, version=4, rows=[["01","50.00"],["02","55"],["03","70"]])
        self.assertEqual(latest_correction(dict(history=[b,a])),
                         dict(before=3, after=4, changes=[("02","60","55")]))
        self.assertIsNone(latest_correction(dict(history=[b,{"policy": {}},a])))

    def test_revision_breakdown_uses_only_replacement_pair(self):
        from .review_context import correction_review
        original = dict(action="import", policy=self.p, version=1, rows=[["01","1000"],["02","0.01"]])
        updated = dict(original, version=2, rows=[["01","999.99"],["02","0.01"],["03","12"]])
        later = dict(updated, version=3, rows=updated["rows"]+[["04","300"]])
        self.assertEqual(correction_review(dict(history=[later, updated, original]))["summary"],
                         "Accepted total 1,000.01 USD → 1,012 USD. Revised days −0.01 USD. "
                         "New days (1) +12 USD. Net change +11.99 USD.")
        self.assertNotIn("summary", correction_review(dict(history=[
            dict(updated, rows=updated["rows"][:1]), original])))
        self.assertIsNone(correction_review(dict(history=[
            dict(updated, policy=self.p | {"scope":"Other"}), original])))

    def test_offsetting_credit_corrections_are_not_savings(self):
        from .review_context import correction_review
        a = dict(action="import", policy=self.p | {"kind":"credits"}, version=1,
                 rows=[["01","0.000001"],["02","1"]])
        b = dict(a, version=2, rows=[["01","0"],["02","1.000001"]])
        summary = correction_review(dict(history=[b,a]))["summary"]
        self.assertIn("1.000001 credits → 1.000001 credits", summary)
        self.assertIn("Net change 0 credits", summary)

    def test_projection_bridge_requires_same_terms_and_dates(self):
        from .review_context import correction_review
        old = dict(action="import", policy=self.p, version=1, rows=[["01","10"]],
                   result=dict(method="A", outlook="$60"))
        new = dict(old, version=2, rows=[["01","8"]], result=dict(method="B", outlook="$80"))
        def compare(event):
            return correction_review(dict(history=[event, old]))
        self.assertIn("$60 (A) → $80 (B)", compare(new)["projection"])
        for edit in (dict(rows=new["rows"]+[["02","3"]]), dict(result={}),
                     dict(policy=dict(self.p, limit=50))):
            self.assertNotIn("projection", compare(new | edit))

    def test_decision_baseline_requires_the_same_cycle_terms_and_coverage(self):
        from .review_context import since_decision
        note = dict(action="note", note="Check rates", version=2, policy=self.p, result={"used": "$12"},
                    rows=[["01", "12"]])
        now = dict(note, action="import", version=3, result={"used": "$11"},
                   rows=[["01", "10"], ["02", "1"]])
        state = dict(now, history=[now, note])
        self.assertEqual(since_decision(state)["summary"],
                         "Revised days · 1. New days · 1. Recorded · $12 → $11.")
        for changes in (dict(history=[now]), dict(note="Other"), dict(rows=[["02", "1"]]),
                        dict(history=[now, dict(note, policy={}), note]),
                        dict(policy=dict(self.p, scope="Other")), dict(rows=[["01","10"],["01","1"]])):
            self.assertIsNone(since_decision(state | changes))

    def test_same_pace_explanation_requires_matching_days_and_complete_estimates(self):
        from .review_context import since_decision
        days = [[f"2028-03-{i:02}", "4500" if i <= 7 else "8000"] for i in range(1, 15)]
        old = dict(through="2028-03-14", pace="$8,000", method="Steady week · v1",
                   projected="$215,500", outlook="$215,500")
        note = dict(action="note", version=4, policy=self.p, at="2028-03-15T05:00:00+00:00",
                    rows=days, note="Check", result=old)
        current = dict(old, method="Trend · v1", projected="$215,100", outlook="$264,500")
        state = dict(note, history=[note], result=current, rows=[["2028-03-01", "4100"]] + days[1:])

        def compare(current=True, **edits):
            fresh = dict(current=current, cutoff="2028-03-14")
            return since_decision(state | edits, fresh)["explanation"]

        self.assertIn("from $215,500 to $215,100", compare())
        self.assertFalse(compare(False))
        self.assertFalse(compare(rows=days))
        self.assertFalse(compare(rows=state["rows"][:-1] + [["2028-03-14", "7999.99"]]))
        self.assertFalse(compare(result=dict(current, method="Scheduled · Trend · v1")))
        self.assertFalse(compare(result=dict(current, projected="")))

    def test_saved_outlooks_are_distinct_from_charges_and_need_both_cutoffs(self):
        from .review_context import since_decision
        note = dict(action="note", note="Check", policy=self.p, version=4, at="2028-03-04T21:00:00+00:00",
                    rows=[["2028-03-01", "4"], ["2028-03-02", "4"], ["2028-03-03", "4"]],
                    result=dict(used="$12", method="Pace", outlook="$120", through="2028-03-03"))
        now = dict(note, action="import", version=5, rows=note["rows"] + [["2028-03-04", "8"]],
                   result=dict(used="$20", method="Trend", outlook="$150", through="2028-03-04"))
        state = dict(now, history=[now, note])
        fresh = dict(current=True, cutoff="2028-03-04")
        reading = since_decision(state, fresh)
        self.assertEqual(reading["outlook"], "Estimated close · $120 (Pace) → $150 (Trend).")
        self.assertEqual(reading["summary"], "Revised days · 0. New days · 1. Recorded · $12 → $20.")
        for coverage in (None, dict(fresh, current=False), dict(fresh, cutoff="2028-03-05")):
            self.assertFalse(since_decision(state, coverage)["outlook"])
        for older in (dict(note, at="2028-03-05"), dict(note, result={}), dict(note, at="")):
            self.assertFalse(since_decision(dict(state, history=[now, older]), fresh)["outlook"])
        for change in ({"limit": "20"}, {"plans": {"2028-03-08": {}}}, {"paused": True}):
            self.assertIsNone(since_decision(dict(state, policy=self.p | change), fresh))

    def test_recorded_movement_uses_only_exact_accepted_values(self):
        from .review_context import since_decision
        for unit, old, now, label in (
            ("USD", "100", "1500", "Recorded spend rose $1,400."),
            ("USD", "999999999999.99", "999999999999.98", "Recorded spend fell $0.01."),
            ("credits", "0.000001", "0.000002", "Recorded usage rose by 0.000001 credits."),
            ("USD", "10", "9", "Recorded total unchanged."),
        ):
            note = dict(action="note", version=1, policy=dict(self.p, kind=unit), note="Verify rate",
                        rows=[["01", old]], result={})
            rows = [["01", now]] + ([["02", "1"]] if now == "9" else [])
            result = since_decision(dict(note, history=[note], rows=rows))
            self.assertEqual(result["movement"], label)
            self.assertFalse(result["outlook"])

    def test_latest_replacement_does_not_hide_earlier_revisions_or_invent_a_zero(self):
        from .review_context import since_decision
        note = dict(action="note", version=1, policy=self.p, note="Investigate", result={},
                    rows=[["01", "4"], ["02", "0"], ["03", "20"]])
        first = dict(note, action="import", version=2, rows=[["01", "3"], ["02", "0"], ["03", "20"]])
        last = dict(first, version=3, rows=[["01", "3"], ["02", "1"], ["03", "20.00"], ["04", "0"]])
        comparison = since_decision(dict(last, history=[last, first, note]))
        self.assertEqual(comparison["changes"], [("01", "4", "3"), ("02", "0", "1"), ("04", None, "0")])
        self.assertEqual(comparison["movement"], "Recorded total unchanged.")
