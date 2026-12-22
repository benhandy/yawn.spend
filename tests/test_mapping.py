"""Exercise server-side replay, refusal and statement controls through Workspace."""
from base64 import b64encode
import json
from pathlib import Path
import unittest

from opportunities.onboard import preview


def example(name):
    return (Path(__file__).resolve().parents[1]/'examples'/'mapping'/name).read_bytes()


def read(raw, **kw):
    return preview(None, dict(op='onboard',files=[b64encode(raw).decode()],bindings={},**kw))


def start(raw):
    v = read(raw)
    return read(raw, mapping=dict(path=[],stamp=v['mapOffer']['stamp']))['mapping']


def step(raw, m, move=None):
    return read(raw, mapping=dict(path=m['path'],stamp=m['stamp'],**({} if move is None else dict(move=move))))


class DocumentMapping(unittest.TestCase):
    def test_payment_is_a_reference_not_an_amount(self):
        raw = example('april.xlsx')
        v = read(raw)
        self.assertNotIn("AI-440",json.dumps(v))
        m = start(raw)
        self.assertEqual(m['rows'][10][1], 'Sheet 2 · B2')
        v = step(raw,m,[10])
        self.assertFalse(v['trust']['reviewable'])
        m = v['mapping']
        self.assertEqual(m['sum'],'USD 800.00')
        self.assertEqual(m['rows'][15][2],m['rows'][16][2])
        wrong = step(raw,m,[15])
        self.assertEqual(wrong['mapping']['stage'],'hold')
        self.assertFalse(wrong['trust']['checkedBalance'])
        self.assertNotIn('total',wrong)
        correct = step(raw,m,[16])
        self.assertEqual((correct['total'],correct['due']),('819','660'))
        self.assertEqual(correct['driver']['source'],'Sheet 2 · B3')
        self.assertEqual(correct["mapping"]["beforePayment"],"USD 860.00")
        self.assertEqual(correct['trust']['dispute'],'disputed')
        self.assertFalse(correct['trust']['paymentAuthorized'])
        self.assertEqual(correct,step(raw,correct['mapping']))
        correct.pop('mapping')
        self.assertNotIn('AI-440',json.dumps(correct))
        self.assertNotIn('R-2',json.dumps(correct))

    def test_incomplete_range_and_unknown_tail(self):
        raw = example('may.csv')
        m = start(raw)
        for i in [m['first'],m['last']]:
            v = step(raw,m,[i,i])
            self.assertFalse(v['trust']['checkedCharges'])
            self.assertIn('outside',v['mapping']['reason'])
        v = step(raw,m,[m['first'],m['last']])
        self.assertEqual(v['due'],'420')
        self.assertEqual(start(example('extra.xlsx'))['stage'],'hold')

    def test_exact_document_and_decision_binding(self):
        raw = example('scale.csv')
        m = start(raw)
        self.assertEqual(m['options'],['KWD 1.200','KWD 1,200.000'])
        answers = []
        for i,expected in enumerate(('3.4','3400')):
            n = step(raw,m,[m['decimal'],i])['mapping']
            self.assertEqual(step(raw,n,[n['first'],n['last']])['due'],expected)
            answers.append(n)
        with self.assertRaises(ValueError):
            step(raw,dict(answers[0],path=answers[1]['path']))
        for changed in (raw+b'\n',raw.replace(b'KWD',b'BHD'),raw.replace(b'209',b'208'),
                        raw.replace(b'1.200',b'1.201'),raw.replace(b'Compute',b'Input tokens')):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                step(changed,answers[0])
        for key,a,b in [(b'Account',b'AC-1',b'AC-2'),(b'Billing period',b'2026-02',b'2026-03')]:
            scoped=key+b','+a+b'\n'+raw
            chosen=start(scoped)
            with self.assertRaises(ValueError):
                step(scoped.replace(a,b),chosen)

    def test_no_client_money_or_unsupported_roles(self):
        raw = example('may.csv')
        m = start(raw)
        for move in ([True],[2.0],[],[-1],[1000],[3,2],[4,3],[3,3,4],['420'],[0,0]):
            with self.subTest(move=move), self.assertRaises(ValueError):
                step(raw,m,move)
        for change in (dict(total=420),dict(path=[[]]),dict(role='item'),dict(move=None)):
            with self.assertRaises(ValueError):
                read(raw,mapping={**dict(path=[],stamp=m['stamp']),**change})
        with self.assertRaises(ValueError):
            preview(None,dict(files=[b64encode(raw).decode()],mapping=dict(path=[],stamp=m['stamp'])))

    def test_no_overriding_missing_or_contradictory_evidence(self):
        raw = example('may.csv')
        for r in (raw.replace(b'420',b'421'),raw.replace(b'Invoice total,420.00\n',b''),
                  raw+b'Other credit,5.00\n',raw+b'Invoice total,420.00\n',
                  raw+b'Invoice number,A-112\n', raw.replace(b'Chat inference',b'Unknown deduction')):
            v = read(r)
            if 'mapOffer' in v:
                m = start(r)
                if m['stage']=='charges':
                    v = step(r,m,[m['first'],m['last']])
            self.assertFalse(v['trust']['checkedBalance'])
            self.assertFalse(v['trust']['checkedCharges'])

    def test_qualifications_and_placeholders_are_not_evidence(self):
        raw = example('may.csv')
        for original in (raw, raw.replace(b',',b': ').replace(b'Activity: Billed value',b'Activity Billed value')):
            for phrase in (b'Entered in error',b'For reference',b'Under investigation',b'Charge withheld',
                           b'Deduct later',b'Without charge',b'Uncharged',b'Uncertain cost'):
                bad=original.replace(b'Chat inference',phrase)
                v=read(bad)
                if 'mapOffer' in v:
                    self.assertEqual(start(bad)['stage'],'hold')
            for identity in (b'INV-N/A',b'ESTIMATE-42',b'PROFORMA-543',b'INVOICE-00000',b'INV-UNAVAILABLE'):
                bad=original.replace(b'A-105',identity)
                if 'mapOffer' in read(bad):
                    self.assertEqual(start(bad)['stage'],'hold')
        for tail in (b'Opening balance,Payments\n',b'Receipt ID,Invoice number,Payment applied\n'):
            self.assertNotIn('mapOffer',read(raw+tail))
        for identity in (b'no-invoice',b'VARIOUS',b'INV-TBC',b'MULTIPLE',b'INV-UNK',b'unverified'):
            bad=raw+b'Receipt ID,Invoice number,Payment applied\nR-1,'+identity+b',30\n'
            self.assertNotIn('mapOffer',read(bad))
        self.assertNotIn('mapOffer',read(raw.replace(b'Embeddings',b'Vendor,42\nEmbeddings')))

    def test_section_breaks_never_extend_the_service_schedule(self):
        raw = example('may.csv').replace(b'420.00',b'430.00')
        for title in (b'Payments', b'Notes', b'Invoice', b'Receipts', b'Remittances', b''):
            bill = raw+title+b'\nTransfer,10.00\n'
            self.assertEqual(start(bill)['stage'],'hold')

    def test_unreadable_worksheet_qualifications(self):
        from io import BytesIO
        from zipfile import ZipFile
        out = BytesIO()
        with ZipFile(BytesIO(example('april.xlsx'))) as src, ZipFile(out,'w') as dst:
            for name in src.namelist():
                data = src.read(name)
                if name == 'xl/worksheets/sheet1.xml':
                    data = data.replace(b'</worksheet>',b'<headerFooter><oddFooter>Invoice void.</oddFooter></headerFooter></worksheet>')
                dst.writestr(name,data)
        self.assertNotIn('mapOffer',read(out.getvalue()))

    def test_existing_material_warning_cannot_be_replaced_by_review(self):
        bad = example('may.csv').replace(b'Chat inference',b'Under investigation')
        view = read(bad)
        self.assertIn('investigation',{w['kind'] for w in view['warnings']})
        self.assertNotIn('mapOffer',view)
        with self.assertRaises(ValueError):
            read(bad,mapping=dict(path=[],stamp='0'*64))

    def test_amount_first_and_complete_statement_controls(self):
        raw=b'Q-119,Invoice number\nUSD,Currency\nAmount,Description\n18,Storage\n23,Hosting\n41,Invoice total\n41,Due now\n'
        m=start(raw)
        self.assertEqual(m['rows'][m['first']][1],'Record 4 · A · line 4')
        self.assertEqual(step(raw,m,[2])['due'],'41')
        duplicate=raw+b'42,Invoice total\n'
        self.assertEqual(start(duplicate)['stage'],'hold')

    def test_explicitly_separate_payments_cannot_be_reassigned(self):
        raw=example('may.csv')
        note=b'Separate payment for invoice X-222: USD 420.00\n'
        bill=raw+note
        m=start(bill)
        self.assertEqual(m['rows'][-1][0],'separate')
        self.assertEqual(step(bill,m,[2])['due'],'420')
        for bad in (note.replace(b'X-222',b'A-105'),note.replace(b'X-222',b'A105'),
                    note.replace(b'USD',b'EUR'),note.replace(b'X-222',b'NA'),
                    note.replace(b'Separate ',b''), note.rstrip()+b' reversed\n'):
            self.assertEqual(start(raw+bad)['stage'],'hold')

    def test_charge_headings_and_context(self):
        raw = b'Blue River Ltd\nInvoice number: Z-21\nCurrency: EUR\nDescription   Line cost\nGPU hours  25.00\nInvoice total: 25.00\nAmount due: 25.00\n'
        m=start(raw)
        self.assertEqual(step(raw,m,[m['first'],m['last']])['total'],'25')
        for bad in (raw.replace(b'Blue River Ltd',b'Under Investigation'),raw.replace(b'Line cost',b'Quantity')):
            if 'mapOffer' in read(bad):
                self.assertEqual(start(bad)['stage'],'hold')

    def test_foreign_receipts_cannot_resolve_local_decimal_ambiguity(self):
        raw = example('scale.csv')
        for n in (b'10.25',b'10,25'):
            for suffix in (b'"Separate payment for invoice X-222: KWD '+n+b'"\n',
                           b'Receipt ID,Invoice number,Payment applied\nR-1,X-222,"'+n+b'"\n'):
                with self.subTest(suffix=suffix):
                    m=start(raw+suffix)
                    self.assertEqual(m['stage'],'decimal')
                    self.assertEqual(m['options'],['KWD 1.200','KWD 1,200.000'])

    def test_captions_and_counts_cannot_override_currency_or_cost(self):
        raw=example('may.csv')
        for heading in (b'No Money Owed', b'No Remittance Required', b'All Prices In Euros',
                        b'Canadian Dollars', b'In Hundreds', b'In Pence'):
            bill=heading+b'\n'+raw
            if 'mapOffer' in read(bill):
                self.assertEqual(start(bill)['stage'],'hold')
        for description in (b'Number of seats',b'Token count',b'GPU hours'):
            bill=raw.replace(b'Activity,Billed value',b'Item,Value').replace(b'Chat inference',description)
            if 'mapOffer' in read(bill):
                self.assertEqual(start(bill)['stage'],'hold')

    def test_qualifications_above_a_standalone_title(self):
        body = b'Invoice\nInvoice number: U-81\nCurrency: USD\nDescription  Line cost\nHosting  100\nInvoice total: 100\nAmount outstanding: 100\n'
        for note in (b'In Pounds',b'In EUR',b'Without Charge',b'Non Payable',b'GBP Denominated'):
            bill = note+b'\n'+body
            if 'mapOffer' in read(bill):
                self.assertEqual(start(bill)['stage'],'hold')

    def test_quantity_and_price_extensions(self):
        for name,expected in (('rates.csv','checked'),('rate-error.csv','hold')):
            raw=example(name)
            m=start(raw)
            self.assertEqual(m['rows'][3][:3],['qty','Record 4 · B · line 4','2'])
            self.assertEqual(m['rows'][4][:3],['rate','Record 4 · C · line 4','£25.00'])
            v=step(raw,m,[2])
            self.assertEqual(v['mapping']['stage'],expected)
            if expected=='checked':
                self.assertEqual(v['total'],'74')
                self.assertEqual(v['driver']['amount'],'GBP 50.00')
                self.assertEqual(v,step(raw,v['mapping']))
            else:
                self.assertIn('Record 5 · D · line 5', v['mapping']['reason'])
                self.assertNotIn('total',v)
        for original,replacement in [('£8.00','$8.00'),('3,£8.00','-3,£8.00'),
                                     ('3,£8.00','0,£8.00'),('3,£8.00','3,£8.01'),
                                     ('3,£8.00','3,'),('3,£8.00',',£8.00')]:
            raw=example('rates.csv').replace(original.encode(),replacement.encode())
            v=read(raw)
            if v.get('mapOffer'):
                m=start(raw)
                if m['stage']=='charges':
                    v=step(raw,m,[m['first'],m['last']])
            self.assertFalse(v['trust']['checkedCharges'])

    def test_sparse_controls_cannot_borrow_units_or_price(self):
        prefix = example('rates.csv').decode().split('Invoice total')[0]
        for column in (',', ',,'):
            for role, amount, total, due in (
                ('Tax', 10, 84, 84), ('Credit applied', 10, 64, 64),
                ('Invoice credit', 10, 64, 64), ('Discount', 10, 64, 64),
                ('Invoice total', 74, 74, 74), ('Amount due', 74, 74, 74),
                ('Payment applied to this invoice', 10, 74, 64),
            ):
                with self.subTest(role=role, column=column):
                    rows = [f'Invoice total,,,GBP {total}.00', f'Amount due,,,{due}']
                    sparse = f'{role}{column}{amount}'
                    if role in ('Invoice total', 'Amount due'):
                        rows[int(role == 'Amount due')] = sparse
                    else:
                        rows.insert(int(role.startswith('Payment')), sparse)
                    raw = (prefix + '\n'.join(rows)).encode()
                    v = read(raw)
                    if v.get('mapOffer'):
                        m = start(raw)
                        if m['stage'] == 'charges':
                            v = step(raw, m, [2])
                    self.assertFalse(v['trust']['checkedCharges'])

    def test_native_extensions_need_all_three_tokens(self):
        raw='Invoice number: P-217\nCurrency: GBP\nActivity  Units  Unit rate  Extended price\nCloud hosting  2  £6.50  £13.00\nStorage  3  £1.00  £3.00\nInvoice total: £16.00\nAmount due: £16.00'.encode()
        m=start(raw)
        self.assertEqual(step(raw,m,[2])['due'],'16')
        bare = raw.replace(': £16.00'.encode(), b'    16.00')
        for separator in (b'    ', b'\t', b'\t\t', b' \t '):
            ambiguous = bare.replace(b'    ', separator)
            self.assertFalse(read(ambiguous)['trust']['checkedCharges'])
            if 'mapOffer' in read(ambiguous):
                self.assertEqual(start(ambiguous)['stage'], 'hold')
        summary = bare.replace(b'Invoice total', b'Summary\nInvoice total')
        self.assertEqual(step(summary, start(summary), [2])['due'], '16')
        for change in ('3  £2.00','3','£1.00'):
            bill=raw.replace('3  £1.00'.encode(),change.encode())
            if 'mapOffer' in read(bill):
                model=start(bill)
                if model['stage']=='charges':
                    self.assertFalse(step(bill,model,[2])['trust']['checkedCharges'])
                else:
                    self.assertEqual(model['stage'],'hold')
