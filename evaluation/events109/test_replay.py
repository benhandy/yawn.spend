from itertools import islice
from unittest import TestCase

from .panel import DAY, FUTURES, cycle
from .replay import score, snapshot, trace


class EventStudy(TestCase):
    def test_receipt_and_posting_are_independent(self):
        _, events, charges = cycle(8, 'finished')
        line = charges[0]
        self.assertIsNone(snapshot(events, charges, line.posted)[1])
        self.assertIsNotNone(snapshot(events, charges, events[1].received)[1])
        _, events, charges = cycle(0, 'finished')
        late = charges[0]._replace(posted=charges[0].posted+DAY)
        now = charges[0].posted
        self.assertIsNone(snapshot(events, [late]+charges[1:], now)[1])
        self.assertEqual(snapshot(events, [late]+charges[1:], now+DAY)[1]['amount'], '1200')

    def test_equal_amount_cannot_identify_run(self):
        _, events, charges = cycle(0, 'finished')
        line = charges[0]
        now = line.posted
        for change in [dict(scope=('Account B', 'compute', 'USD')),
                       dict(scope=('Account A', 'other', 'USD')),
                       dict(scope=('Account A', 'compute', 'credits')),
                       dict(day=line.day-DAY), dict(run='r2'), dict(job='shared'), dict(ref='')]:
            self.assertIsNone(snapshot(events, [line._replace(**change)]+charges[1:], now)[1])
        conflict = events[1]._replace(received=events[1].at-DAY)
        self.assertIsNone(snapshot([events[0], conflict], charges, now)[1])

    def test_indistinguishable_bills_before_late_charge(self):
        ok, late = [list(trace(*cycle(0, case))) for case in ('finished', 'late')]
        self.assertEqual(ok[:12], late[:12])
        self.assertEqual(late[8][-1]['exact'], '6800')
        self.assertTrue(late[12][2])
        self.assertFalse(late[12][-1])
        self.assertEqual(late[12][1]-ok[12][1], 200)
        self.assertEqual(score(0, 'finished')['overruns'], 0)
        self.assertEqual(score(0, 'late')['delayed'], 1)

    def test_schedule_is_not_execution(self):
        a, b = [cycle(0, case) for case in ('recurring', 'cancelled')]
        self.assertEqual(list(islice(trace(*a), 11)), list(islice(trace(*b), 11)))
        self.assertFalse(any(x[-1] for x in trace(*b)))
        self.assertEqual([score(0, k)['overruns'] for k in ('recurring', 'cancelled')], [1, 0])

    def test_context_cannot_change_alerts(self):
        for case in FUTURES:
            policy, events, charges = cycle(0, case)
            self.assertEqual([x[:-1] for x in trace(policy, events, charges)],
                             [x[:-1] for x in trace(policy, [], charges)])
