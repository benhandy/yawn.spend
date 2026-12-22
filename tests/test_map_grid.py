"""Fictional grid examples. These tests assert source roles, never settlement."""
import json
import unittest
from io import BytesIO
from zipfile import ZipFile

from benchmark.workbook import workbook
from evidence import map_grid, tables


SCOPE = [['Invoice number', 'EX-32'], ['Currency', 'GBP']]
SCHEDULE = [['Activity', 'Billed value'], ['Compute', 32], ['Storage', 32]]
BASE = b'Invoice number,EX-32\nCurrency,GBP\nActivity,Billed value\nCompute,32\n'


def rows(raw):
    result = map_grid.parse(raw)
    assert all(len(row) == 5 and all(isinstance(x, str) for x in row) for row in result)
    assert len({row[1] for row in result}) == len(result)
    return result


class SourceCoordinates(unittest.TestCase):
    def test_workbook_scope_and_references(self):
        raw = workbook({
            'Statement': SCOPE + [['Invoice total', 64], ['Dispute status', 'Disputed']],
            'Details': [[], ['', 'Billed value', '', 'Activity'], ['', 32, '', 'Storage'],
                        ['', 'Billed value', '', 'Activity'], ['', 32, '', 'Compute']],
            'Receipts': [['Invoice number', 'Receipt ID', 'Payment applied'],
                         ['EX-21', 'R1', 12], ['EX-32', 'R2', 12], ['', 'R3', 12]]})
        result = rows(raw)
        self.assertEqual([row[0] for row in result], ['invoice', 'currency', 'total', 'dispute',
                         'header', 'item', 'context', 'item', 'context', 'receipt', 'receipt', 'receipt'])
        self.assertEqual(result[5], ['item', 'Sheet 2 · B3', '32', 'Storage', ''])
        self.assertEqual(result[7][1], 'Sheet 2 · B5')
        self.assertIsInstance(result[5][2], tables.SheetNumber)
        self.assertEqual([row[4] for row in result[-3:]], ['EX-21', 'EX-32', ''])
        self.assertIn('R2', result[-2][3])

    def test_records_and_physical_lines(self):
        raw = ('Invoice number,Currency\r\nEX-32,GBP\r\n\r\nLine ID,Description,Amount\r\n'
               '0,"Café,\r\ninference",12.50\r\n1,Storage,12.50\r\nInvoice total,,25.00').encode()
        result = rows(raw)
        self.assertEqual(result[-3], ['item', 'Record 5 · C · line 5', '12.50', 'Café,\r\ninference', '0'])
        self.assertEqual(result[-2], ['item', 'Record 6 · C · line 7', '12.50', 'Storage', '1'])
        self.assertEqual(result[-1][0], 'total')

    def test_signed_components_and_summary(self):
        raw = BASE + (b'Credit applied,5\nCredit reversal,1\nTax,2\nCharges subtotal,33\n'
                      b'Invoice total,30\nOpening balance,5\nAmount paid,7\nClosing balance,28')
        for sep in (b',', b'\t', b';'):
            self.assertEqual([r[0] for r in rows(raw.replace(b',', sep))],
                             ['invoice', 'currency', 'header', 'item', 'credit', 'item', 'tax',
                              'subtotal', 'total', 'opening', 'paid', 'closing'])

    def test_structured_and_flat_json(self):
        result = rows(json.dumps({'Statement': dict(SCOPE), 'Items': [
            {'Service': 'Compute', 'Amount': 1.256}, {'Amount': '2.221', 'Service': 'Storage'}],
            'Totals': {'Invoice total': '3.477'}}).encode())
        self.assertEqual([r[0] for r in result], ['invoice', 'currency', 'header', 'item', 'item', 'total'])
        self.assertEqual(result[4][1], 'Record 1 · Field 2 · Item 2 · Field 1')
        self.assertIsInstance(result[3][2], tables.Numeric)
        self.assertIs(type(result[4][2]), str)
        records = [dict(Invoice='EX-32', Currency='GBP', Service=name, Amount='10')
                   for name in ('Compute', 'Invoice total')]
        for raw in (json.dumps(records), '\n'.join(map(json.dumps, records))):
            self.assertEqual([r[0] for r in rows(raw.encode())],
                             ['header', 'invoice', 'currency', 'item', 'total'])

    def test_adjustment_ids_are_checked_but_not_applied_as_invoice_references(self):
        raw = (b'Invoice number,EX-32\nCurrency,GBP\nLine ID,Service,Line amount\n'
               b'1,Compute,30\n2,Tax,3\n3,Credit applied,1')
        self.assertEqual([r[4] for r in rows(raw)[-3:]], ['1', '', ''])
        with self.assertRaises(tables.Invalid):
            rows(raw.replace(b'2,Tax', b'3,Tax'))

    def test_status_context(self):
        for flag in ('No', 'Not disputed', 'Resolved', 'No open disputes', 'Closed'):
            self.assertEqual(rows(BASE + b'Dispute status,' + flag.encode())[-1][0], 'context')
        self.assertEqual(rows(BASE + b'Note,The invoice is in dispute.')[-1][0], 'dispute')

    def test_decimal_comma_prose_does_not_consume_the_grid_budget(self):
        raw = b'Description        Amount\n------------------------\nStorage             1,00'
        self.assertEqual(rows(raw), [])
        with self.assertRaises(tables.Invalid):
            rows(BASE + b'=SUM(A1),32')

    def test_no_table(self):
        self.assertEqual(rows(b'Invoice: XX-3\nDescription   Charge\nCompute       2.20'), [])


class Coverage(unittest.TestCase):
    def hold(self, raw):
        try:
            result = rows(raw)
        except tables.Invalid:
            return
        self.assertTrue(not result or any(row[0] == 'unknown' for row in result), result)

    def test_whole_record(self):
        for row in (b'Invoice number,EX-33', b'Currency,EUR', b'Credit reversal,-1', b'Possible offset,10',
                    b'Draft invoice', b'Credit pending,2', b'Storage,2,,10', b'Note,Disputed EUR 2',
                    b'Unapplied payment,1', b'Activity,Billed value,Billed value', b'Usage fee,37'):
            with self.subTest(row=row):
                self.hold(BASE + row)
        self.hold(BASE.replace(b'Billed value', b'Count'))
        self.hold(BASE.replace(b'Billed value', b'Billed value,Unit rate'))
        self.hold(BASE.replace(b'EX-32', b'Placeholder'))
        self.hold(BASE.replace(b'EX-32', b'DRAFT-30'))

    def test_all_tabs(self):
        for title, data in (('Notes', [['Fee', 10]]), ('Orders', [['Invoice number', 'OTHER']]),
                            ('Draft', SCHEDULE), ('Charges', SCHEDULE)):
            self.hold(workbook({'Invoice': SCOPE + SCHEDULE, title: data}))
        out = BytesIO(workbook({'Invoice': SCOPE + SCHEDULE}))
        with ZipFile(out, 'a') as archive:
            archive.writestr('xl/comments1.xml', '<comments/>')
        self.hold(out.getvalue())

    def test_ids_and_metadata(self):
        header = b'Receipt ID,Invoice number,Payment applied\n'
        for identity in (b'0', b'R-000', b'Receipt-0', b'Unknown', b'pending', b'tbd', b'redacted', b'rx', b''):
            self.hold(BASE + header + b'RX,EX-32,10\n' + identity + b',EX-32,10')
        self.hold(BASE + header + b'R3,ex-32,10')
        self.hold(BASE + header.replace(b'Invoice number', b'Invoice ID') + b'R3,EX-32,10')
        self.hold(b'Invoice,Account,Currency,Line ID,Service,Amount\n'
                  b'EX-32,AC,GBP,0,Compute,10\nEX-32,AB,GBP,1,Storage,10')
        self.hold(b'Invoice,Currency,Line ID,Service,Amount\n'
                  b'EX-32,GBP,0,Compute,10\nEX-32,GBP,0,Storage,10')

    def test_json_unknown_and_conflicting(self):
        self.hold(b'{"Invoice":"A1","Currency":"GBP","Items":[{"Service":"Calls","Amount":4}],"Due fee":3}')
        self.hold(b'[{"Invoice":"A1","Currency":"GBP","Service":"Calls","Amount":4,"Amount":5}]')
        self.hold(b'[{"Service":"Calls","Amount":1},{"Service":"Calls","Amount":2,"Fee":1}]')

    def test_safe_error(self):
        with self.assertRaises(tables.Invalid) as caught:
            rows(BASE + b'Receipt ID,Invoice number,Payment applied\nPrivate-placeholder,EX-32,4')
        self.assertNotIn('Private', str(caught.exception))
