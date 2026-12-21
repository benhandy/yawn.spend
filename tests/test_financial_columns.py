"""Cross-representation checks on the ordinary Workspace API."""
import csv
from io import StringIO
import json
from unittest import TestCase

from benchmark.workbook import workbook
from evidence.ordinary import review


def formats(rows):
    for sep in ',\t':
        f = StringIO()
        writer = csv.DictWriter(f, list(rows[0]), delimiter=sep)
        writer.writeheader()
        writer.writerows(rows)
        yield f.getvalue().encode()
    yield json.dumps(rows).encode()
    yield workbook({'Items':[list(rows[0]), *[list(r.values()) for r in rows]]})


COVER = dict(InvoiceID='private',Currency='EUR',InvoiceTotal='80',Due='80')


class Columns(TestCase):
    def check(self, rows, expected='80'):
        for raw in formats(rows):
            with self.subTest(magic=raw[:4]):
                v,follow = review([raw])
                self.assertIsNone(follow)
                self.assertNotIn('private',str(v))
                self.assertEqual(v['trust']['checkedBalance'], expected is not None, v)
                self.assertEqual(v.get('due'),expected,v)

    def test_distinct_posting_columns(self):
        values = ['Line amount','Tax amount','Payment amount','Invoice total','Balance due']
        rows = [dict(Invoice='private',Currency='EUR') | dict.fromkeys(values,'') | {key:value}
                for key,value in zip(values,['80','15','15','95','80'])]
        self.check(rows)
        self.check(rows[::-1])
        self.check(rows + [rows[1]],None)
        self.check([r|{'Payment ID':'P'} for r in rows],None)
        self.check([*rows[:2],rows[2]|{'Invoice':'I2'},*rows[3:]],None)

    def test_charge_dimensions_do_not_prove_ownership_or_rates(self):
        for row in (dict(CostCenter='West',Project='Alpha',AllocatedCharge='80'),
                    dict(AprilCharge='30',MayCharge='50'),
                    dict(Plan='Plan 321',Seats='4',UnitPrice='20',LineTotal='80'),
                    dict(Meter='Hosting',RequestCount='2',TokenCount='120',ListPrice='88',BilledAmount='80')):
            self.check([COVER|row])
            self.check([COVER|row|dict(UnknownAdjustment='0')],None)
            self.check([COVER|row|dict(Due='81')],None)
            self.check([COVER|row|dict(Currency='')],None)

    def test_sparse_tax_and_printed_subtotal(self):
        rows = [COVER|dict(Service='Compute',LineAmount='30',TaxAmount='',Subtotal=''),
                COVER|dict(Service='Storage',LineAmount='40',TaxAmount='10',Subtotal='70')]
        self.check(rows)
        self.check([rows[1],rows[0]])
        for override in [dict(Subtotal='69'),dict(TaxAmount='20'),dict(InvoiceID='N/A')]:
            self.check([rows[0],rows[1]|override],None)

    def test_signed_credit_is_a_posting_not_a_second_deduction(self):
        rows = [COVER|dict(Service='Storage',ChargeAmount='100',CreditAmount=''),
                COVER|dict(Service='Service credit',ChargeAmount='',CreditAmount='-20')]
        self.check(rows)
        self.check([rows[0],rows[1]|dict(CreditAmount='20')],None)
        self.check([COVER|dict(Service='Storage',ChargeAmount='100',CreditAmount='20')])
        self.check([COVER|dict(Service='Storage',ChargeAmount='100',CreditAmount='-20')],None)

    def test_discount_has_its_own_line_reference_and_limit(self):
        rows = [COVER|dict(LineID='A',ChargeAmount='70',DiscountAmount='10'),
                COVER|dict(LineID='B',ChargeAmount='25',DiscountAmount='5')]
        self.check(rows)
        self.check([rows[0],rows[1]|dict(LineID='A')],None)
        self.check([rows[0]|dict(DiscountAmount='-15'),rows[1]|dict(DiscountAmount='30')],None)

    def test_a_discount_limit_cannot_choose_a_scale(self):
        row = COVER|dict(LineID='X',ChargeAmount='1.234',DiscountAmount='200',InvoiceTotal='1034',Due='1034')
        self.check([row],None)
        self.check([row|dict(ChargeAmount='1234')],'1034')

    def test_payment_state_is_not_an_identifier(self):
        for status in ['DECLINED','Failed','Unallocated','OTHER-INVOICE','Bounced']:
            raw = dict(invoice_id='A',currency='USD',invoice_total=100,due=80,
                       items=[dict(service='Compute',amount=100)],
                       payments=[dict(receipt_id=status,amount=20)])
            self.assertFalse(review([json.dumps(raw).encode()])[0]['ready'])

    def test_hidden_scale_or_nonposting_qualifiers(self):
        for marker in ['in K USD','USD 000s','in USD M','100x','non-posting','preliminary','omit']:
            raw = dict(invoice_id='A',currency='USD',invoice_total=100,due=100,
                       items=[dict(service='Compute '+marker,amount=100)])
            self.assertFalse(review([json.dumps(raw).encode()])[0]['ready'],marker)
