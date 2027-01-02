"""Alert memory and immutable first-outlook snapshot, without a live worker."""
from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import Mock, patch

from . import watch
from .watch_math import scenario


class Alerts(TestCase):
    def test_escalate_despite_previous_pace_spike_and_avoid_repeat(self):
        policy, _, _ = scenario(1)
        result = dict(status="projected", risk_band=14, outlook_band=9, outlook_risk=False,
                      reached=False, headline="Recent pace")
        old = watch._snapshot(None)

        def transition(**changes):
            nonlocal old
            revised = result | changes
            state = watch._transition(old, policy, revised, False)
            old = dict(state, result=revised, policy=policy, acknowledged=True)
            return state

        self.assertTrue(transition()["notice"])
        self.assertTrue(transition()["acknowledged"])
        elevated = dict(outlook_band=10, outlook_risk=True, risk_band=12)
        self.assertIn("Risk increased", transition(**elevated)["notice"])
        self.assertIn("Review now", transition(**elevated, urgent=True)["notice"])
        self.assertFalse(transition(**elevated)["notice"])
        self.assertFalse(transition(**elevated, urgent=True)["notice"])
        self.assertIn("Risk increased", transition(**elevated, exhausted=True)["notice"])

    @patch("enterprise.watch._record")
    def test_original_preserves_first_outlook_after_correction_and_legacy_snapshots(self, record):
        policy, rows, day = scenario(0)
        policy.update(interval=15)
        for i, row in enumerate(rows, 1):
            row[1] = str(i)
        now = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)
        watch._check(None, Mock(), watch._snapshot(None), policy, rows, "import", now)
        first = record.call_args.args[-1]
        self.assertEqual(first["original"], dict(at=str(day), limit="180000", value="$120",
                         outlook="$465", outlook_exact="465", method="Trend · v1"))
        for original in (first["original"], dict(at=str(day), limit="180000", value="$120")):
            watch._check(None, Mock(), first | dict(original=original), policy, scenario(0)[1],
                         "import", now, corrected=True)
            self.assertEqual(record.call_args.args[-1]["original"], original)
