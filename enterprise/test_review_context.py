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
