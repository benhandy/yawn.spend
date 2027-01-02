"""Representation and scope invariants through the public local reader."""
import csv
from io import StringIO
from itertools import product
import json
from unittest import TestCase

from benchmark.workbook import workbook
from evidence.ordinary import review


COVER = {'Invoice':'Q-118', 'Currency':'CAD', 'Invoice total':'104', 'Amount paid':'4', 'Due':'100'}
ITEMS = [
    {'Line ID':str(i), 'Service':label, 'Line amount':amount, 'Disputed':flag}
    for i, (label, amount, flag) in enumerate([
        ('Compute','50','no'), ('Compute','50','yes'), ('Service credit','-10','no'),
        ('Tax','14','no')], 1)
]
ROWS = [COVER | line for line in ITEMS]


def text(rows, delimiter=','):
    out = StringIO()
    w = csv.DictWriter(out, list(rows[0]), delimiter=delimiter)
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def matrix(rows):
    return [list(rows[0]), *[list(row.values()) for row in rows]]


def preview(raw, **answers):
    return review([raw], {'0':answers})[0]


class Normalization(TestCase):
    def exact(self, raw, **answers):
        v = preview(raw, **answers)
        self.assertEqual(v['trust']['state'], 'verified', v)
        self.assertEqual((v['total'], v['due'], v['currency']), ('104','100','CAD'))
        self.assertEqual(v['trust']['dispute'], 'disputed')
        self.assertFalse(v['trust']['paymentAuthorized'])
        self.assertEqual(v['normalized'], dict(charges=4, controls=1, payment='4', credit='10', tax='14'))
        self.assertNotIn('Q-118', json.dumps(v))

    def test_invariant(self):
        for reverse, rotate, local in product((False,True), range(3), (False,True)):
            rows = []
            for row in ROWS[::-1] if reverse else ROWS:
                keys = list(row)
                ordered = keys[rotate:] + keys[:rotate]
                rows.append({('Product' if k == 'Service' else k):
                             row[k] + (',00' if local else '.00') if k in
                             ('Line amount','Invoice total','Amount paid','Due') else row[k] for k in ordered})
            for raw in (text(rows), text(rows,'\t'), json.dumps(rows).encode(),
                        '\n'.join(map(json.dumps, rows)).encode(), workbook({'Billing':matrix(rows)})):
                with self.subTest(reverse=reverse,rotate=rotate,local=local,format=raw[:4]):
                    self.exact(raw)

    def test_item_ownership(self):
        self.exact(json.dumps(dict(COVER,items=ITEMS)).encode())
        raw = text(ROWS)
        self.exact(b'Billing report\n\n' + raw)
        self.exact(raw + b'\n')
        lines = raw.splitlines(True)
        self.exact(b''.join(lines[:2]+[lines[0]]+lines[2:]))
        for first in ('Items','Summary'):
            sheets = {'Summary':matrix([COVER]),'Items':matrix([
                {'Invoice':COVER['Invoice'],'Currency':'CAD'} | line for line in ITEMS])}
            self.exact(workbook({first:sheets[first], **sheets}))

    def test_counterexamples(self):
        for updates in ({'Invoice':'Q-119'}, {'Line ID':'2'}, {'Currency':'NZD'},
                        {'Invoice total':'109'}, {'Due':'98'}, {'Amount paid':'0'},
                        {'Service':'Compute excluded'}, {'Line amount':'-50'}, {'Disputed':'unclear'}):
            with self.subTest(updates=updates):
                v = preview(text([ROWS[0]|updates, *ROWS[1:]]))
                self.assertFalse(v['trust']['checkedBalance'])
                self.assertNotIn('due',v)
        for updates in ({'Invoice tax':'0'}, {'Invoice credit':'-10'}, {'Dispute status':'no'},
                        {'Payment ID':'B'}, {'Currency':' '}, {'Project':'Do not bill'},
                        {'Customer hold':'yes'}, {'Invoice':'N/A'}):
            self.assertFalse(preview(text([r|updates for r in ROWS]))['ready'], updates)
        self.assertFalse(preview(text([*ROWS,ROWS[0]]))['ready'])

    def test_charges_survive_an_unexplained_gap(self):
        raw = b'Invoice,Service,Charge,Invoice total,Due,Currency\n' + b'\n'.join(
            b'A100,' + row + b',250,200,USD' for row in (b'Compute,100', b'Storage,50', b'Tokens,100'))
        v = preview(raw)
        self.assertEqual(v['checkedItemSum'],'250')
        self.assertEqual(v['printedDue'],'200')
        self.assertNotIn('payment',v['normalized'])
        self.assertNotIn('due',v)
        self.assertFalse(v['ready'])
        self.assertEqual(v['trust']['facts']['charges'],'verified')
        self.assertEqual(v['trust']['state'],'discrepancy')

    def test_number_answer_expires(self):
        raw = b'Invoice,Product,Amount,Invoice Total,Due,Currency\nI,Compute,1.234,1.234,1.234,USD'
        q = preview(raw)['items'][0]['question']
        for opt in q['options']:
            choice = opt['value']
            self.assertEqual(preview(raw,numbers=choice)['due'],
                             '1234' if opt['convention']=='comma' else '1.234')
            self.assertFalse(preview(raw.replace(b'I,',b'J,'),numbers=choice)['ready'])

    def test_unkeyed_summary(self):
        def make(number):
            cover = {k:v for k,v in COVER.items() if k != 'Invoice'}
            items = [{'Invoice':number,'Currency':'CAD'} | line for line in ITEMS]
            return workbook({'Summary':matrix([cover]),'Items':matrix(items)})
        raw = make('Q-118')
        choice = preview(raw)['items'][0]['question']['options'][0]['value']
        self.exact(raw,link=choice)
        self.assertFalse(preview(raw,link='separate')['ready'])
        self.assertFalse(preview(make('Q-119'),link=choice)['ready'])

    def test_separate_invoices(self):
        raw = text(ROWS+[r|{'Invoice':'I-9'} for r in ROWS])
        q = preview(raw)['items'][0]['question']
        self.assertEqual(q['key'],'invoice')
        for opt in q['options']:
            self.exact(raw,invoice=opt['value'])
            self.assertFalse(preview(raw.replace(b'I-9',b'I-8'),invoice=opt['value'])['ready'])

    def test_metered_rate_and_scope(self):
        raw = (b'Invoice,Product,Input tokens,Price per million tokens,Currency,Invoice total,Due\n'
               b'A,Inference,400000,5,USD,2,2')
        self.assertEqual(preview(raw)['due'],'2')
        for old,new in ((b'Inference',b'Output tokens'), (b'million',b'thousand'),
                        (b'400000',b'40000'), (b'Input tokens',b'Requests')):
            self.assertFalse(preview(raw.replace(old,new))['trust']['checkedBalance'])
        for service in ('Output tokens — API', 'Output tokens (Bogotá)'):
            self.assertFalse(preview(raw.replace(b'Inference',service.encode()))['ready'])
        cached = raw.replace(b'Input tokens',b'Cached input tokens')
        for service in (b'Uncached input tokens', b'Non-cached input tokens'):
            self.assertFalse(preview(cached.replace(b'Inference',service))['ready'])
        self.assertFalse(preview(b'Invoice,Model,Input tokens,Output tokens,Date\nI,X,12,37,2026-02-01')['ready'])

    def test_payment_scope_and_missing_balance(self):
        raw = (b'Invoice,Currency,Service,Amount,Invoice Total,Due,Opening Balance,Payment Applied to This Invoice\n'
               b'I-1,USD,Compute,100,100,125,50,25')
        self.assertFalse(preview(raw)['ready'])
        partial = preview(text([{k:v for k,v in r.items() if k!='Due'} for r in ROWS]))
        self.assertEqual(partial['trust']['state'],'partial')
        self.assertNotIn('due',partial)
        self.assertEqual(partial['trust']['facts']['charges'],'verified')

    def test_identifier_namespaces(self):
        for label in ('Invoice ID','Invoice number'):
            sheet = [[label,'Currency','Service','Amount'],['81','EUR','Hosting',20]]
            summary = [['Invoice ID','Currency','Invoice total','Amount due'],['81','EUR',20,20]]
            view = preview(workbook({'Items':sheet,'Summary':summary}))
            self.assertEqual(view['trust']['checkedBalance'],label=='Invoice ID')
        for marker in ('Payment','Disputed','Tax'):
            book = workbook({'Billing':matrix(ROWS),'Codes':[['Region','Code'],[marker,'99']]})
            self.assertFalse(preview(book)['ready'])

    def test_billing_period_and_units(self):
        row = dict(invoice='PrivateCanary',currency='USD',service='Compute',amount=30,
                   invoiceTotal=60,amountDue=60,billingPeriod='2026-03')
        other = dict(row,service='Storage')
        self.assertTrue(preview(json.dumps([row,other]).encode())['ready'])
        for change in (dict(billingPeriod='2026-04'),dict(service='Storage comped'),
                       dict(service='Storage x1000USD'),dict(service='Storage under review')):
            self.assertFalse(preview(json.dumps([row,other|change]).encode())['ready'])

    def test_probe_preserves_legacy_budget(self):
        from unittest.mock import patch
        from evidence import tables
        with patch.object(tables,'MAX_CELLS',8), tables.limited():
            value = preview(b'{"invoice":"I","currency":"USD","description":"Hosting","amount":42}')
            self.assertEqual(value['total'],'42')

    def test_unkeyed_continuations(self):
        rows = [ROWS[0]] + [dict.fromkeys(COVER,'') | {'Currency':'CAD'} | i for i in ITEMS[1:]]
        raw = text(rows)
        first = preview(raw)
        self.assertNotIn('total',first)
        token = first['items'][0]['question']['options'][0]['value']
        self.exact(raw,link=token)
        self.assertFalse(preview(raw,link='separate')['ready'])
        self.assertFalse(preview(raw.replace(b'Q-118',b'Q-119'),link=token)['ready'])
        for change in ({'Invoice':'Q-2'}, {'Currency':'NZD'}, {'Line ID':'1'},
                       {'Due':'100'}, {'Amount paid':'5'}, {'Line amount':'60'}):
            bad = text([rows[0], rows[1]|change, *rows[2:]])
            v = preview(bad,link=token)
            self.assertFalse(v['ready'])
            self.assertNotIn('question',v['items'][0])
            self.assertNotIn('CAD ',str(v))

    def test_inclusion_is_not_clearance(self):
        self.exact(text([r|{'Included in invoice':'yes'} for r in ROWS]))
        for flag in ('no','unknown',''):
            v = preview(text([r|{'Included in invoice':flag} for r in ROWS]))
            self.assertFalse(v['trust']['checkedBalance'])

    def test_notice_is_a_warning_only(self):
        for record in (dict(invoice='91',disputed=True,reason='PrivateCanary'),
                       dict(invoiceId='92',disputeStatus='Disputed',disputedAmount=42)):
            v = preview(json.dumps(record).encode())
            self.assertEqual(v['trust']['dispute'],'disputed')
            self.assertFalse(v['ready'])
            self.assertNotIn('due',v)
            self.assertNotIn('total',v)
            self.assertNotIn('PrivateCanary',str(v))

    def test_gap_does_not_clear_dispute_or_assert_an_ambiguous_amount(self):
        wrong = text([r|{'Invoice total':'103'} for r in ROWS])
        v = preview(wrong)
        self.assertEqual(v['trust']['dispute'],'disputed')
        self.assertIn('dispute',v['detail'])
        self.assertFalse(v['ready'])
        self.assertNotIn('due',v)
        uncertain = b'Invoice,Currency,Service,Amount,Invoice total,Due\nB,EUR,Storage,1.250,1.100,1.100'
        v = preview(uncertain)
        self.assertFalse(v['ready'])
        self.assertNotIn('EUR',str(v))

    def test_document_precision_precedes_repeated_control_comparison(self):
        for first, second in [('0.25','0.75'),('0,25','0,75')]:
            mark = first[1]
            rows = [dict(Invoice='I',Currency='USD',Service=name,Amount=value,
                         InvoiceTotal=total,Due='1') for name,value,total in
                    [('Compute',first,'1'+mark+'000'),('Storage',second,'1')]]
            self.assertEqual(preview(text(rows))['due'],'1')
            rows[1]['InvoiceTotal'] = '1000'
            self.assertFalse(preview(text(rows))['ready'])
