"""Presentation checks independent of model choice."""
from datetime import timedelta
from unittest import TestCase

from . import watch_math, watch_report


class Reports(TestCase):
    def test_actual_minus_original_without_display_rounding(self):
        policy, rows, day = watch_math.scenario(3)
        state = dict(policy=policy, rows=rows, result=watch_math.evaluate(policy, rows, day),
                     original=dict(outlook_exact="215500", outlook="$215,500"))
        self.assertIn("$48,000 below", watch_report.variance(state))
        state["original"] = dict(outlook_exact="167500001/1000", outlook="$167,500")
        self.assertIn("<$0.01 below", watch_report.variance(state))
        state["original"] = dict(value="$167,500")
        self.assertFalse(watch_report.variance(state))

    def test_chart_reconstructs_long_horizon_without_inventing_stale_points(self):
        policy, rows, day = watch_math.scenario(1)
        policy = policy | {"end": str(day + timedelta(days=100))}
        result = watch_math.evaluate(policy, rows, day)
        graph = watch_report.plot(policy, rows, result)
        self.assertEqual(len(graph["future"].split()), 102)
        self.assertEqual(graph["actual"].split()[-1], graph["future"].split()[0])
        stale = watch_math.evaluate(policy, rows, day + timedelta(days=2))
        graph = watch_report.plot(policy, rows, stale)
        self.assertFalse(graph["future"] or graph["shade"])
