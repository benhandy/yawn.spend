import unittest
from base64 import b64encode
from benchmark.workbook import workbook
from evidence.ordinary import review
from opportunities.onboard import preview


def schedule(ref='F1', paid='7', key=None, extra=None, tab="Items", label="Seats"):
    head = [['Supplier','Example'], ['Invoice number',ref], ['Account','A1'],
            ['Billing period','2026-02'], ['Currency','USD'], ['Invoice total','20'],
            ['Payment received',paid], ['Amount due','13']]
    rows = [['Description','Quantity','Rate','Amount','Category'],[label,'2','10','20','Subscription']]
    if key:
        rows.insert(0,['Invoice number',key])
    return workbook({'Summary':head,tab:rows,**(extra or {})})


class ScheduleTest(unittest.TestCase):
    def test_preview_revalidate_and_undo(self):
        def upload(raw, group):
            return preview(None,dict(files=[b64encode(raw).decode()],choices={'0':group}))
        raw = schedule()
        pending = upload(raw,{})
        self.assertEqual(pending['trust']['state'],'clarification')
        self.assertNotIn('due',pending)
        token = pending['items'][0]['question']['options'][0]['value']
        v = upload(raw,{'link':token})
        self.assertEqual(v['trust']['facts']['association'],'user_confirmed')
        self.assertEqual(v['due'],'13')
        self.assertEqual(upload(raw,{}),pending)
        for other, choice in [(schedule('F2'),token),(raw,'separate'),(schedule(paid='6'),token),
                              (schedule(key='F2'),token),(schedule(extra={'More':[['Total','20']]}),token)]:
            hold = upload(other,{'link':choice})
            self.assertFalse(hold['ready'])
            self.assertNotIn('due',hold)

    def test_no_override_for_conflicting_qualifiers(self):
        for raw in [schedule(tab=t) for t in ('Items EUR','Excluded items','Disputed','Invoice F2',
                                             'Account A2','Non-billable')] + [
                schedule(label=l) for l in ('Seats in cents','Seats USD cents','Seats eur','Seats written off')]:
            v = review([raw])[0]
            self.assertNotIn('question',v['items'][0])
            self.assertFalse(v['ready'])

    def test_source_key_and_scoped_boundary(self):
        for title in ('Items EUR','Unbilled','Excluded items'):
            self.assertFalse(review([schedule(key='F1',tab=title)])[0]['ready'])
        self.assertTrue(review([schedule(key='F1')])[0]['trust']['checkedBalance'])
        self.assertFalse(review([schedule()],workspace_scope='abc')[0]['ready'])
