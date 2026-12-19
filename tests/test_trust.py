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
