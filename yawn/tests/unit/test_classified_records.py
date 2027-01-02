"""Boundary checks for the classified JSON reader."""
import json
import unittest
from unittest.mock import patch

from evidence import classified_records, tables


HEAD = {'Invoice number': 'AC-1', 'Currency': 'USD'}
ITEM = {'Description': 'Compute', 'Qty': '2', 'Rate': 1.25, 'Amount': '2.50',
        'Category': 'Usage', 'Status': ''}
TAIL = {'Subtotal': '2.50', 'Amount due': '2.50'}


def read(obj, stream=False):
    raw = '\n'.join(map(json.dumps, obj)) if stream else json.dumps(obj)
    return classified_records.extract(list(tables._records(raw, depth=8)))


class ClassifiedRecordsTest(unittest.TestCase):
    def test_other_documents_pass_through(self):
        self.assertIsNone(read({'items': [{'Description': 'Compute', 'Amount': '2.50'}]}))

    @patch.object(classified_records.classified, 'build')
    def test_nested_and_reordered(self, build):
        alternate = dict(reversed(list(ITEM.items())))
        read({'response': {'document': {**HEAD, 'details': {'records': [ITEM, alternate]},
                                        'summary': TAIL}}})
        fields, labels, rows = build.call_args.args
        self.assertEqual(len(fields), 4)
        self.assertEqual([v for v, _ in rows[1]], list(ITEM.values())[:2] + ['1.25', '2.50', 'Usage', ''])
        self.assertIsInstance(rows[0][labels.index('Rate')][0], tables.Numeric)
        self.assertNotIn('Compute', str([loc for row in rows for _, loc in row]))

    @patch.object(classified_records.classified, 'build')
    def test_streams(self, build):
        for records in ([HEAD, ITEM, TAIL], [HEAD, ITEM],
                        [{'event': tag, 'payload': data}
                         for tag, data in zip(('issued', 'line', 'closed'), (HEAD, ITEM, TAIL))]):
            self.assertIs(read(records, stream=True), build.return_value)
            self.assertEqual(build.call_args.args[1], list(ITEM))

    def test_do_not_drop_metadata(self):
        doc = {'header': HEAD, 'items': [ITEM], 'summary': TAIL}
        for obj in ({'secret': doc}, {**doc, 'secret': 'secret'},
                    {**doc, 'lines': [ITEM]}, {**doc, 'invoice': HEAD},
                    {**doc, 'items': [ITEM, dict(ITEM, extra='secret')]},
                    {**doc, 'items': [dict(ITEM, Rate=True)]},
                    [doc, doc], [HEAD, ITEM, {'summary': TAIL, 'secret': 'secret'}],
                    [HEAD, ITEM, ITEM, HEAD], [TAIL, ITEM, HEAD]):
            with self.assertRaises(tables.Invalid) as error:
                read(obj)
            self.assertNotIn('secret', str(error.exception))

    def test_tagged_stream_rejects_unmatched_records(self):
        header = {'kind': 'invoice', 'data': HEAD}
        tail = {'kind': 'summary', 'data': TAIL}
        for middle in ({'kind': 'charge', 'data': ITEM, 'note': 'secret'},
                       {'kind': 'refund', 'data': ITEM},
                       {'kind': 'charge', 'fields': ITEM},
                       {'kind': 'summary', 'data': ITEM}):
            with self.assertRaises(tables.Invalid):
                read([header, middle, tail], stream=True)

    def test_build_preserves_decimal_and_blank_status(self):
        doc = read({'header': HEAD, 'charges': [ITEM], 'totals': TAIL})
        self.assertIsInstance(doc.lines[0]['rate'][0], tables.Numeric)
        self.assertTrue(doc.blank_status)
