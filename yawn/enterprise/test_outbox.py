from unittest import TestCase

from .outbox import threads


class Inbox(TestCase):
    def test_urgent_update_keeps_both_revisions_and_moves_thread_to_top(self):
        events = [dict(version=i, action="scheduled", result=dict(status=status), notice=notice)
                  for i, (status, notice) in enumerate([
                      ("projected", "Attention needed"), ("stale", "Evidence overdue"),
                      ("projected", "Review now"), ("projected", "Risk increased")])]
        groups = threads(events[::-1])
        self.assertEqual([[e["version"] for e in g] for g in groups], [[3, 2, 0], [1]])
        self.assertEqual(events[0]["notice"], "Attention needed")

    def test_do_not_merge_across_decisions_corrections_or_closed_cycles(self):
        prior = dict(version=1, action="scheduled", result=dict(status="projected"), notice="Review now")
        latest = dict(prior, version=3)
        for changes in (dict(action="ack"), dict(action="save"), dict(action="archive", result={}),
                        dict(result=dict(status="over")), dict(result=dict(status="closed")),
                        dict(result=dict(status="paused")), dict(notice="Corrected evidence · review")):
            middle = dict(prior, version=2, notice="") | changes
            groups = threads([latest, middle, prior])
            self.assertEqual(groups[0], [latest])
            self.assertEqual(groups[-1], [prior])
            self.assertEqual(len(groups), 2 + bool(middle["notice"]))

    def test_late_file_and_recovery_stay_separate_from_financial_risk(self):
        events = [dict(version=i, action="scheduled", result=dict(status=status), notice="Update")
                  for i, status in enumerate(["missing", "stale", "watch", "projected", "stale", "projected"])]
        groups = threads(events[::-1])
        self.assertEqual([[e["version"] for e in g] for g in groups], [[5, 3], [4, 2, 1], [0]])
