"""Structural invariants at the boundary between decoding and interpretation."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from benchmark.workbook import workbook
from evidence import shapes, tables


def sheet(raw):
    return shapes.read(raw, tables.read(raw))


class JsonShapes(TestCase):
    def test_flat_equivalence_and_sparse_keys(self):
        a = b'{"invoice":"009","amount":1.230,"disputed":false}'
        b = b'{"amount":-1,"invoice":"010","other":true,"disputed":null}'
        array = b'[' + a + b',' + b + b']'
        for raw in (array, b'{"rows":' + array + b'}', a + b'\n' + b):
            with self.subTest(raw=raw):
                block, = shapes.read(raw, None)
                self.assertEqual((block.sheet, block.title, block.parent), (1, '', False))
                self.assertEqual(block.header, ('invoice', 'amount', 'disputed', 'other'))
                self.assertEqual(block.rows, [(2, ('009', '1.230', 'false', '')),
                                              (3, ('010', '-1', '', 'true'))])
                self.assertIsInstance(block.rows[0][1][1], tables.Numeric)
                self.assertEqual([block], sheet(raw))
        stream = shapes.read(a + b'\n\n' + b, None)
        self.assertEqual(stream[0].rows[1][0], 4)

    def test_preserve_parent_and_distinct_child_sources(self):
        record = (b'{"invoiceId":"09","total":12.00,"lineItems":['
                  b'{"invoiceId":"9","amount":6.00,"disputed":true},'
                  b'{"invoiceId":"9","amount":6.00,"disputed":true}]}')
        for raw in (record, b'{"invoice":' + record + b'}', b'[' + record + b']'):
            with self.subTest(raw=raw):
                parent, detail = shapes.read(raw, None)
                self.assertEqual((parent.sheet, parent.parent), (1, True))
                self.assertEqual(parent.header, ('invoiceId', 'total'))
                self.assertEqual(parent.rows, [(2, ('09', '12.00'))])
                self.assertIsInstance(parent.rows[0][1][1], tables.Numeric)
                self.assertEqual((detail.sheet, detail.title, detail.parent), (2, 'lineItems', False))
                self.assertEqual(detail.header, ('invoiceId', 'amount', 'disputed'))
                self.assertEqual(detail.rows, [(2, ('9', '6.00', 'true')), (3, ('9', '6.00', 'true'))])
                self.assertIsInstance(detail.rows[0][1][1], tables.Numeric)

    def test_one_complete_parent_or_no_result(self):
        parent = b'{"invoice":"1","items":[{"amount":1}]}'
        for raw in (b'[' + parent + b',' + parent + b']', parent + b'\n' + parent,
                    b'{"invoice":"1"}\n' + parent, b'{"items":[{"amount":1}]}',
                    b'{"invoice":"1","items":[]}', b'{"invoice":"1","items":[{}]}',
                    b'{"invoice":"1","items":[{"amount":1}],"taxes":[]}',
                    b'{"invoice":"1","items":[{"amount":1}],"other":{"value":1}}',
                    b'{"invoice":"1","unbilled":[{"amount":1}]}',
                    b'{"invoice":"1","items":[{"amount":1},{"amount":{"value":1}}]}',
                    b'{"key":1," KEY ":2}'):
            with self.subTest(raw=raw):
                self.assertIsNone(shapes.read(raw, None))

    def test_decode_errors_are_bounded_and_do_not_echo(self):
        for raw in (b'{"private":1,"private":2}', b'{"private":"=1"}',
                    b'{"private":1,"items":[{"fee":"@private"}]}',
                    b'{"private":1,"items":[{"fee":Infinity}]}',
                    b'{"private":1}\n{', b'[' * 10000 + b'private',
                    b'{"private":1,"items":[{"amount":"a' + b'a' * tables.MAX_LENGTH + b'"}]}'):
            with self.subTest(raw=raw[:30]), self.assertRaises(tables.Invalid) as caught:
                shapes.read(raw, None)
            self.assertNotIn('private', str(caught.exception))

    def test_late_keys_and_parent_share_one_cell_budget(self):
        # Parent header and row occupy 2 cells. Child header and two sparse
        # records occupy 6 cells, including the late column on the first row.
        raw = b'{"id":"1","items":[{"a":1},{"a":2,"b":3}]}'
        with patch.object(tables, 'MAX_CELLS', 8), tables.limited():
            self.assertEqual(len(shapes.read(raw, None)), 2)
            self.assertEqual(tables._limits.get()[1], 0)
        with patch.object(tables, 'MAX_CELLS', 7), self.assertRaises(tables.Invalid):
            shapes.read(raw, None)


class SheetShapes(TestCase):
    def test_repeated_split_header_keeps_source_and_identical_transactions(self):
        heading = b'Invoice,Period,Period,,Line,Invoice\nID,Start,End,Description,Amount,Total\n'
        line = b'A,2026-03-01,2026-03-31,Compute,1,2\n'
        raw = (b'Invoice export\nGenerated on,2026-04-01\n\nPage 1 of 2\n' +
               heading + line + b'\nPage 2 of 2\n' + heading + line)
        source = tables.read(raw)
        before = deepcopy(source)
        block, = shapes.read(raw, source)
        self.assertEqual(before, source)
        self.assertEqual(block.header, ('Invoice ID', 'Period Start', 'Period End',
                                        'Description', 'Line Amount', 'Invoice Total'))
        self.assertEqual([i for i, _ in block.rows], [7, 12])
        self.assertEqual(block.rows[0][1], block.rows[1][1])
        for bad in (raw.replace(b'2 of 2', b'2 of 3'), raw.replace(b'1 of 2', b'2 of 2'),
                    raw.replace(b'Amount,Total', b'Total,Amount', 1), raw + heading,
                    raw.replace(b'Page 2 of 2', b'Page 3 of 3')):
            with self.subTest(raw=bad):
                self.assertIsNone(sheet(bad))

    def test_worksheet_titles_values_and_extra_tables_preserved(self):
        raw = workbook({'Reference Data': [['Key', 'Value'], ['Y', 0]],
                        'Service Items': [['Invoice', 'Description', 'Amount'],
                                          [], ['A', 'Embedding', 1.25]]})
        first, second = sheet(raw)
        self.assertEqual((first.sheet, first.title), (1, 'Reference Data'))
        self.assertEqual((second.sheet, second.title), (2, 'Service Items'))
        self.assertEqual(second.rows, [(3, ('A', 'Embedding', '1.25'))])
        self.assertIsInstance(second.rows[0][1][2], tables.SheetNumber)

    def test_repeated_header_and_sparse_rows(self):
        raw = b'Product\tAmount\tComment\nA\t3\n\nProduct\tAmount\tComment\nA\t3\n'
        block, = sheet(raw)
        self.assertEqual(block.rows, [(2, ('A', '3', '')), (5, ('A', '3', ''))])
        with patch.object(tables, 'MAX_CELLS', 11), self.assertRaises(tables.Invalid):
            sheet(raw)

    def test_do_not_drop_unsafe_preambles_or_unnamed_values(self):
        raw = b'Description,Amount\nCompute,12\n'
        for bad in (b'Draft\n' + raw, b'Amounts in cents\n' + raw, b'Unpaid items\n' + raw,
                    raw + b'Other,1,2\n', raw + b'Description,Amount\n',
                    b'Description,,Amount\nA,2,1\n', b'Amount,AMOUNT\n2,1\n'):
            with self.subTest(raw=bad):
                self.assertIsNone(sheet(bad))

    def test_deadlines_and_disconnect_propagate(self):
        raw = b'{"invoice":"1"}'
        with self.assertRaises(TimeoutError), tables.limited(-1):
            shapes.read(raw, None)
        with tables.watching(lambda: True), self.assertRaises(tables.Disconnected):
            shapes.read(raw, None)
