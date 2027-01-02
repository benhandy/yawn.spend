import json
import unittest
from evidence.ordinary import review
from evidence.trust import classify


def bill(status=None):
    row = {'Description':'Seats','Quantity':'2','Rate':'8','Category':'Subscription','Amount':'16'}
    if status is not None:
        row['Status'] = status
    return json.dumps({'header':{'Invoice ID':'Q3','Currency':'USD'},'items':[row],
                       'summary':{'Total charges':'16','Amount due':'16'}}).encode()


class TrustTests(unittest.TestCase):
    def test_dispute_evidence(self):
        for status, expected in [(None,'not_disclosed'),('','unknown'),('Not disputed','undisputed'),
                                 ('Disputed in full (included in total)','disputed')]:
            view, doc = review([bill(status)])
            trust = view['trust']
            self.assertEqual(trust['dispute'],expected)
            self.assertTrue(trust['checkedBalance'])
            self.assertEqual(trust['facts']['payments'],'unknown')
            self.assertFalse(trust['paymentAuthorized'])
            self.assertIsNone(doc)

    def test_gap_can_open_only_for_review(self):
        raw = b'Item,Currency,Amount\nCompute,EUR,10\nTotal charges,EUR,11\nAmount due,EUR,10'
        view, doc = review([raw])
        self.assertTrue(view['trust']['reviewable'])
        self.assertFalse(view['ready'])
        self.assertEqual(view['trust']['state'],'discrepancy')
        self.assertFalse(view['trust']['checkedCharges'])
        self.assertNotIn('due',view)
        self.assertIsNone(doc)

    def test_absence_is_not_zero(self):
        base = dict(ready=True,items=[],total='30',reconciled=True,currency='USD')
        self.assertFalse(classify(base)['checkedBalance'])
        self.assertTrue(classify(dict(base,due='0'))['checkedBalance'])
        for extra in [dict(ready=False),dict(reconciled=False),dict(conflict='product'),
                      dict(due_authority='printed only'),dict(items=[{'question':{'key':'numbers'}}])]:
            self.assertFalse(classify(dict(base,due='0',**extra))['checkedBalance'])

    def test_unhandled_evidence_cannot_be_dropped(self):
        for extra in ('Payment applied to invoice','Unapplied payment','Opening debt','Disputed',
                      'Dispute','chargeBack','accountBalance','Paid to date','Credit applied','Applied credit',
                      'Written off','Billable','Unallocated receipt','Applied to invoice','Cancelled','Excluded'):
            raw = (f'Invoice ID,Description,Currency,Amount,{extra}\n'
                   'B12,Compute,USD,20,Yes\nB12,Total,USD,20,\n'
                   'B12,Payment received,USD,-5,B11\nB12,Balance due,USD,15,').encode()
            view, doc = review([raw])
            self.assertFalse(view['trust']['checkedBalance'], extra)
            self.assertNotIn('due',view)
            self.assertIsNone(doc)

    def test_dispute_without_inclusion_needs_evidence(self):
        raw = b'Item,Currency,Amount,Status\nCompute,USD,10,Disputed\nTotal,USD,10,\nAmount due,USD,10,'
        v = review([raw])[0]
        self.assertIn('disput',v['items'][0]['error'].lower())
        self.assertFalse(v['ready'])

    def test_no_balance_authority_without_current_total(self):
        raw = b'Item,Currency,Amount\nCompute,USD,10\nPayment received,USD,-1\nAmount due,USD,9'
        v = review([raw])[0]
        self.assertEqual(v['trust']['state'],'partial')
        self.assertNotIn('due', v)
        self.assertEqual(v['printedDue'],'9')
        self.assertIn('unverified', v['bridge'][-1]['label'])

    def test_dated_fallback_cannot_bypass_material_warnings(self):
        for key, value in (('Notes','Disputed'),('Review','Excluded'),('Flag','Contested'),
                           ('Allocation invoice','B11'),('Comment','Already paid')):
            raw = (f'Service date,Invoice ID,Description,Currency,Amount,{key}\n'
                   f'2026-02-01,B12,Compute,USD,20,{value}\n,B12,Total,USD,20,\n'
                   ',B12,Payment received,USD,-5,\n,B12,Balance due,USD,15,').encode()
            self.assertFalse(review([raw])[0]['trust']['checkedCharges'])
        for text in (b'Compute eur', b'Compute no charge', b'Compute in cents'):
            body = raw.replace(b'Allocation invoice',b'Notes').replace(b'Already paid',b'').replace(b'Compute',text)
            self.assertFalse(review([body])[0]['trust']['checkedBalance'])

    def test_payment_owner_cannot_be_overridden_in_notes(self):
        for note in ('Payment applied to previous invoice B11','Unbilled','Do not pay','Paid against B11','Applies to B11 only','B11'):
            raw = ('Service date,Invoice ID,Description,Currency,Amount,Notes\n'
                   '2026-02-01,B12,Compute,USD,20,\n,B12,Total,USD,20,\n'
                   f',B12,Payment received,USD,-5,{note}\n,B12,Balance due,USD,15,').encode()
            self.assertFalse(review([raw])[0]['trust']['checkedBalance'])
            self.assertFalse(review([raw.replace(b'Notes',b'Tracking')])[0]['trust']['checkedBalance'])
