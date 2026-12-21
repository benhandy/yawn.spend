import json
from unittest import TestCase

from evidence.ordinary import review
from evidence.tables import MAX_LENGTH
from evidence.warnings import notice


OPEN = 'Open dispute on this item. Included in the total.'
RESOLVED = 'Dispute resolved in full. Nothing remains in dispute.'


class NoteWarnings(TestCase):
    def test_held_json_and_jsonl_preserve_only_current_reports(self):
        for note, expected in ((OPEN, 'disputed'), (RESOLVED, 'unknown'),
                               ('This charge is not disputed.', 'unknown')):
            bill = {'Invoice ID': 'PrivateInvoice', 'Currency': 'USD'}
            rows = [bill | {'Line ID': 'PrivateA', 'Amount': '12.00', 'Notes': 'Routine'},
                    bill | {'Line ID': 'PrivateB', 'Amount': '16.00', 'Notes': note}]
            for data in (json.dumps(rows), '\n'.join(map(json.dumps, rows))):
                with self.subTest(note=note, data=data):
                    view, follow = review([data.encode()])
                    self.assertEqual(view['trust']['dispute'], expected)
                    self.assertFalse(view['ready'])
                    self.assertFalse(view['trust']['checkedBalance'])
                    self.assertFalse(view['trust']['checkedCharges'])
                    self.assertIsNone(follow)
                    self.assertTrue({'due', 'total', 'contested'}.isdisjoint(view))
                    self.assertNotIn('Private', str(view))
                    self.assertNotIn(note, str(view))

    def test_notes_are_independent_within_one_document(self):
        records = [{'notes': RESOLVED}, {'notes': 'Open dispute, nothing paid.'},
                   {'Notes': 'No open disputes.'}]
        self.assertEqual(notice(json.dumps({'items': records}).encode()), 'reported')
        self.assertEqual(notice(json.dumps(records[:1]).encode()), '')

    def test_only_bounded_explicit_note_text_is_evidence(self):
        for row in ({'Line ID': OPEN}, {'Notes ID': OPEN}, {'Notes': None},
                    {'Notes': 'If disputed, contact support.'}, {'Notes': 'Dispute policy'},
                    {'Notes': 'Open dispute?'}, {'Notes': OPEN + ' ' * MAX_LENGTH},
                    {'Notes': OPEN + '\x00'}):
            self.assertEqual(notice(json.dumps(row).encode()), '', row)
