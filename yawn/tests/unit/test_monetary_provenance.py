"""Exact inputs to financial prose survive every presentation path."""
import re
from unittest import TestCase

from evidence.ordinary import review


class Provenance(TestCase):
    def inspect(self, raw):
        v,follow = review([raw])
        self.assertIsNone(follow)
        indexed = {(a['path'],a['offset']):a for a in v.get('assertions',[])}
        def check(obj,path):
            if isinstance(obj,list):
                for i,x in enumerate(obj):
                    check(x,f'{path}/{i}')
            if isinstance(obj,dict):
                for k,x in obj.items():
                    if k!='assertions':
                        check(x,path+'/'+k)
            if isinstance(obj,str):
                for match in re.finditer(r'(USD|EUR) (−?[0-9,]+(?:\.\d+)?)',obj):
                    a = indexed.pop((path,match.start()))
                    self.assertEqual(a['currency'],match[1])
                    from decimal import Decimal
                    self.assertEqual(Decimal(a['amount']),Decimal(match[2].replace(',','').replace('−','-')))
        check(v,'')
        self.assertFalse(indexed)
        return v

    def test_reconciled_source_and_explanation(self):
        raw = b'Invoice,Currency,Service,Amount,Invoice total,Due\nA,USD,Storage,25,55,55\nA,USD,Compute,30,55,55'
        view = self.inspect(raw)
        facts = view['evidence']['facts']
        self.assertEqual([f['status'] for f in facts],['calculated','reconciled','reconciled'])
        self.assertEqual(view['evidence']['witnesses']['billed'],2)
        self.assertTrue(facts[-1]['source'].endswith('column F'))
        self.assertFalse(view['trust']['paymentAuthorized'])

    def test_unexplained_difference_is_never_a_payment(self):
        view = self.inspect(b'Invoice,Currency,Service,Amount,Invoice total,Due\nI,EUR,Storage,100,100,70')
        last = view['evidence']['facts'][-2:]
        self.assertEqual([f['status'] for f in last],['reported','unexplained'])
        self.assertEqual(last[-1]['amount'],'30')
        self.assertNotIn('due',view)
        self.assertFalse(view['trust']['reviewable'])

    def test_question_does_not_leak_provisional_facts(self):
        raw = b'Invoice,Currency,Service,Amount,Invoice total,Due\nA,EUR,Storage,1.250,1.250,1.250'
        view = self.inspect(raw)
        # A printed example and total for each of two interpretations.
        self.assertEqual([a['mode'] for a in view['assertions']], ['conditional'] * 4)
        self.assertCountEqual([a['amount'] for a in view['assertions']], ['1.25', '1250'] * 2)
        self.assertEqual({a['path'].split('/')[-1] for a in view['assertions']}, {'example','detail'})
        self.assertNotIn('evidence',view)
        self.assertNotIn('assertions',self.inspect(raw.replace(b'1.250,1.250',b'1.100,1.250')))

    def test_arithmetic_conflict_indexed_without_verified_amount(self):
        v = self.inspect(b'Invoice,Currency,Service,Amount,Invoice total,Due\nA,USD,Storage,25,50,50')
        self.assertNotIn('total',v)
        self.assertTrue(v['assertions'])
        self.assertEqual({a['mode'] for a in v['assertions']},{'discrepancy'})
