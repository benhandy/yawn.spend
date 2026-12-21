"""A clarification is local to the file and the exact path of decisions."""
import base64
import unittest

from opportunities import clarify, onboard


class ClarifyTests(unittest.TestCase):
    def test_changed_source_or_decision_cannot_reuse_confirmation(self):
        raw = (b'Invoice,Currency,Service,Amount,Invoice total,Amount due\n'
               b'A22,EUR,Compute,1.200,3.400,3.400\nA22,EUR,Storage,2.200,3.400,3.400')
        def ask(raw, option=None):
            return onboard.preview(None, dict(files=[base64.b64encode(raw).decode()],
                choices={'0': {'numbers': option['value']}} if option else {},
                bindings={'0': {'numbers': option['binding']}} if option else {}))
        v = ask(raw)
        self.assertEqual(v['nextQuestion'], 0)
        a, b = v['items'][0]['question']['options']
        self.assertTrue(ask(raw, a)['trust']['checkedBalance'])
        self.assertNotEqual(ask(raw, a)['due'], ask(raw, b)['due'])
        with self.assertRaises(ValueError):
            ask(raw.replace(b'A22', b'A23'), a)
        with self.assertRaises(ValueError):
            ask(raw, dict(a, value=b['value']))

    def test_priority_and_prior_choices(self):
        files = [b'one', b'two']
        view = dict(items=[dict(question=dict(key=k, options=[dict(value='x')]))
                           for k in ['credit','invoice']])
        clarify.prepare(view, files, {'0': {'numbers':'comma'}})
        self.assertEqual(view['nextQuestion'], 1)
        stamp = view['items'][0]['question']['options'][0]['binding']
        with self.assertRaises(ValueError):
            clarify.validate(files, {'0':{'credit':'x'}}, {'0':{'credit':stamp}})
        with self.assertRaises(ValueError):
            clarify.validate(files, {'0':{'credit':'x'}}, {})

    def test_decimal_example_is_an_original_ambiguous_cell(self):
        from evidence.ordinary import review
        raw = (b'Invoice,Currency,Service,Amount,Invoice total,Amount due\n'
               b'A22,EUR,Compute,1.200,3.400,3.400\nA22,EUR,Storage,2.200,3.400,3.400')
        v, _ = review([raw])
        question = v['items'][0]['question']
        self.assertEqual(question['references'], [
            dict(source='Sheet 1 · row 2 · column D', label='Printed number', display='1.200')])
        self.assertNotIn('A22', str(v))
        self.assertFalse(v['trust']['checkedBalance'])
