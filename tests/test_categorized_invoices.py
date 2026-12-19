"""Paired changes exercise the public raw-file boundary, including incomplete sources."""
import json
import unittest
from decimal import Decimal

from benchmark.workbook import workbook
from evidence.ordinary import review

HEADER = {'Supplier':'Example Ltd', 'Invoice number':'I1', 'Account':'C1',
          'Billing period':'2026-01', 'Currency':'USD'}
ITEM = {'Description':'Processing', 'Quantity':'2', 'Rate':'50', 'Line total':'100',
        'Category':'Usage', 'Project':'Ops', 'Status':''}
REBATE = dict(ITEM, Description='Discount', Quantity='1', Rate='-10', Category='Credit',
              **{'Line total':'-10'})
TAX = dict(ITEM, Description='Sales tax 5%', Quantity='1', Rate='4.50', Category='Tax',
           **{'Line total':'4.50'})
SUMMARY = {'Subtotal':'90', 'Invoice total':'94.50', 'Payment received':'30', 'Amount due':'64.50'}
DOC = {'header':HEADER, 'items':[ITEM, REBATE, TAX], 'summary':SUMMARY}


def check(obj, **kw):
    return review([json.dumps(obj).encode()], **kw)[0]


class CategorizedInvoiceTest(unittest.TestCase):
    def held(self, view):
        self.assertFalse(view['ready'], view)
        self.assertFalse({'total', 'due', 'reconciled'} & view.keys())

    def test_scoped_tax_and_credit(self):
        v = check(DOC)
        subtotal = Decimal(2) * 50 - 10
        expected = subtotal * Decimal('1.05')
        self.assertEqual(Decimal(v['total']), expected)
        self.assertEqual(Decimal(v['due']), expected - 30)
        self.assertTrue(v['invoice_only'])
        self.assertIn('Blank status',str(v))
        self.held(check(DOC, workspace_scope='Ops'))
        self.held(check(dict(DOC,summary=dict(SUMMARY,Tax='4.50'))))
        for k in SUMMARY:
            self.held(check(dict(DOC,summary={**SUMMARY,k:str(Decimal(SUMMARY[k])+1)})))
        self.held(check(dict(DOC,items=[dict(ITEM,Rate='49'),dict(REBATE,Rate='-8'),TAX])))

    def test_payment_scope(self):
        for label in ('Statement number','Document no'):
            header = {**HEADER, label:'I1'}
            del header['Invoice number']
            self.held(check(dict(DOC,header=header)))
        self.held(check(dict(DOC,header={'Invoice number':'I1','Currency':'USD'})))
        self.held(check(dict(DOC,summary={'Invoice total':'94.50','Closing balance':'94.50'})))
        self.held(check({**DOC,'payment':{'Payment received':'30'},
                         'summary':{'Invoice total':'94.50','Amount due':'64.50'}}))
        v = check(dict(DOC,summary={**SUMMARY,'Opening balance':'5','Amount due':'69.50'}))
        self.assertEqual(v['due'],'69.5')
        self.assertNotIn('invoice_only',v)

    def test_competing_meanings(self):
        for label in ('Account credits','Returned credits','Previous invoice','Prior charges',
                      'Cash receipt','Compute including tax','Processing GBP','Paid','Draft'):
            with self.subTest(label=label):
                self.held(check(dict(DOC,items=[dict(ITEM,Description=label),REBATE,TAX])))
        self.assertTrue(check(dict(DOC,items=[dict(ITEM,Description='Rendering credits'),REBATE,TAX]))['ready'])
        for item in (dict(ITEM,Rate='-50',Quantity='-2'),dict(ITEM,Project='Disputed'),
                     dict(ITEM,Status='Disputed'),dict(ITEM,Category='Payment'),
                     dict(ITEM,Fee='1'),dict(ITEM,Status='excluded')):
            self.held(check(dict(DOC,items=[item,REBATE,TAX])))
        for k,value in [('Invoice number','I1 VOID'),('Billing period','Page 1 of 2')]:
            self.held(check(dict(DOC,header={**HEADER,k:value})))

    def test_workbook_ownership_and_dispute(self):
        charges = [dict(ITEM,Status='Disputed in full (included in total)'),REBATE,TAX]
        rows = [list(ITEM)] + [list(r.values()) for r in charges]
        summary = [list(pair) for pair in (HEADER | SUMMARY).items()]
        def load(prefix):
            return review([workbook({'Statement':summary,'Items':prefix+rows})])[0]
        valid = load([['Invoice number','I1']])
        self.assertTrue(valid['contested'])
        self.assertEqual(valid['due'],'64.5')
        self.held(load([]))
        self.held(load([['Invoice number','I2']]))

    def test_stale_or_wrong_answers_do_not_repair_bad_arithmetic(self):
        self.held(check(dict(DOC,summary={**SUMMARY,'Amount due':'65'}),
                        choices={'0':{'numbers':'dot'}}))

    def test_wrong_percentage_even_when_totals_balance(self):
        for rate in ('Sales tax 4%', 'VAT 5% + 1%', 'Tax 0%'):
            self.held(check(dict(DOC, items=[ITEM, REBATE, dict(TAX,Description=rate)])))

    def test_ambiguous_scale_is_checked_under_each_reading(self):
        item = dict(ITEM, Rate='50,000', **{'Line total':'100,000'})
        summary = {'Invoice total':'100,000','Paid to date':'30,000','Amount due':'70,000'}
        packet = dict(DOC, items=[item], summary=summary)
        self.assertEqual(check(packet)['items'][0]['question']['key'], 'numbers')
        for style, due in [('dot','70000'), ('comma','70')]:
            self.assertEqual(check(packet, choices={'0':{'numbers':style}})['due'], due)
        summary['Amount due'] = '71,000'
        self.held(check(packet, choices={'0':{'numbers':'dot'}}))

    def test_optional_note_does_not_hide_currency_or_amount(self):
        first = {k:v for k,v in ITEM.items() if k != 'Status'}
        flagged = dict(REBATE, Status='Disputed (included in total)')
        for items in ([first,flagged,TAX], [flagged,first,TAX]):
            self.assertTrue(check(dict(DOC,items=items))['contested'])
        first.pop('Rate')
        self.held(check(dict(DOC,items=[flagged,first,TAX])))

    def test_receipts_prove_one_payment(self):
        identity = ['Invoice number','I1']
        lines = [list(x) for x in HEADER.items()] + [list(ITEM),list(ITEM.values()),
                 list(REBATE.values()),list(TAX.values())] + [list(x) for x in SUMMARY.items()]
        def load(owner, second):
            receipts = [owner,['Receipt ID','Posted','Payment amount'],
                        ['R1','2026-02-03','15'],[second,'2026-02-04','15']]
            return review([workbook({'Invoice':lines,'Payments':receipts})])[0]
        valid = load(identity,'R2')
        self.assertEqual(valid['due'],'64.5')
        self.assertIn('Counted once', str(valid['items']))
        self.held(load(identity,'R1'))
        self.held(load(['Invoice number','wrong'],'R2'))

    def test_exclusions_and_unrecognized_rates(self):
        for name in ('Compute (excluded)', 'NOT BILLABLE', 'No charge'):
            self.held(check(dict(DOC, items=[dict(ITEM,Description=name),REBATE,TAX])))
        for name in ('VAT 10％', 'GST 7 per cent', 'Tax 6 pct', 'Tax 6 percent'):
            self.held(check(dict(DOC, items=[ITEM,REBATE,dict(TAX,Description=name)])))

    def test_receipt_cannot_turn_a_statement_into_an_invoice(self):
        invoice = [list(pair) for pair in HEADER.items()] + [list(ITEM), list(ITEM.values()),
                  ['Invoice total','100'],['Payment received','30'],['Amount due','70']]
        receipts = [['Invoice number','I1'],['Receipt ID','Posted','Payment amount'],
                    ['R1','2026-01-10','30']]
        for sheet in (invoice, receipts):
            row = next(r for r in sheet if r[0] == 'Invoice number')
            row[0] = 'Statement number'
            self.held(review([workbook({'Bill':invoice, 'Receipts':receipts})])[0])
            row[0] = 'Invoice number'

    def test_stream_type_is_not_a_charge_category(self):
        packet = [{'type':'header','invoiceNumber':'I2','currencyCode':'USD'},
                  {'type':'line','itemDescription':'Compute','quantity':2,'unitCost':'3','lineAmount':'6'},
                  {'type':'summary','subtotal':'6','balanceForward':'5','paymentsReceived':'1','amountDue':'10'}]
        self.assertEqual(review(['\n'.join(map(json.dumps,packet)).encode()])[0]['due'],'10')

    def test_dispute_uses_original_description_not_normalized_text(self):
        items = [dict(ITEM,Description='GPU ²',Status='Disputed (included in total)'),
                 dict(ITEM,Description='GPU 2',Rate='100',Quantity='1',Status='Undisputed')]
        view = check(dict(DOC,items=items,summary={'Invoice total':'200','Amount due':'200'}))
        self.assertTrue(view['contested'])
        notes = view['items'][0]['notes']
        self.assertTrue(any('item 1,' in s and 'disputed.' in s for s in notes), notes)
        self.assertFalse(any('item 2,' in s and 'disputed.' in s for s in notes))
