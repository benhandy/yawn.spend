import unittest
from evidence.teach_source import capture,sections


class Source(unittest.TestCase):
    def test_gutter_covers_both_sections(self):
        raw=b'Job,Fee,,Settlement,Amount\nCache,20,,Tax,1\n,,,Invoice total,21'
        page, = capture(raw)
        a,b = sections(page)
        self.assertEqual((len(a),len(b)),(2,3))
        self.assertEqual(b[-1][4].source,'Record 3 · E · line 3')
        self.assertCountEqual([c for r in a+b for c in r.values()],[c for r in page for c in r.values()])

    def test_multiline_and_source_boundaries(self):
        rec, = capture(b'Service,Charge\n"One, two",15\n\nStorage,2')
        self.assertEqual(rec[1][0].text,'One, two')
        self.assertEqual(rec[2][1].source,'Record 4 · B · line 4')
        self.assertFalse(capture(b'%PDF-1.5\nCharge,Amount'))
        self.assertFalse(capture(b'<html>Service,Charge</html>'))
