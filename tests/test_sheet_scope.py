"""Physical workbook witnesses remain attached to their original sheets."""
from io import BytesIO
from unittest import TestCase
from xml.sax.saxutils import escape
from zipfile import ZipFile

from evidence.charges import Invalid
from evidence.progressive import Statement
from evidence.sheet_scope import SheetScope
from evidence.teach_source import Cell
from test_table_review import view


IDENTITY = [('Invoice number', 'QN-482'), ('Currency', 'USD')]
CHARGES = [('Service', 'Line amount'), ('Compute', '24.00')]
SUMMARY = [('Invoice total', '24.00'), ('Amount due', '24.00')]
RECEIPT_HEADER = ('Receipt ID', 'Invoice number', 'Currency', 'Applied Amount')
RECEIPT = ('R-481', 'QN-482', 'USD', '7.00')


def tab(number, title, rows):
    sheet = f'Sheet {number}'
    return [{0: Cell(title, sheet)}] + [
        {column: Cell(value, f'{sheet} · {chr(65 + column)}{line}')
         for column, value in enumerate(row)}
        for line, row in enumerate(rows, 1) if row
    ]


def workbook(*sheets):
    output = BytesIO()
    with ZipFile(output, 'w') as archive:
        tabs = []
        links = []
        for number, (title, rows) in enumerate(sheets, 1):
            tabs.append(f'<sheet name="{title}" r:id="s{number}"/>')
            target = f'worksheets/sheet{number}.xml'
            links.append(f'<Relationship Id="s{number}" Target="{target}"/>')
            encoded_rows = []
            for row in rows:
                cells = ''.join(f'<c t="inlineStr"><is><t>{escape(value)}</t></is></c>' for value in row)
                encoded_rows.append(f'<row>{cells}</row>')
            archive.writestr('xl/' + target, f'<worksheet><sheetData>{"".join(encoded_rows)}</sheetData></worksheet>')
        archive.writestr('xl/workbook.xml', '<workbook xmlns:r="http://schemas.openxmlformats.org/'
                         f'officeDocument/2006/relationships"><sheets>{"".join(tabs)}</sheets></workbook>')
        archive.writestr('xl/_rels/workbook.xml.rels', f'<Relationships>{"".join(links)}</Relationships>')
    return output.getvalue()


def answer_roles(raw):
    offer = view(raw)['inspectOffer']
    result = view(raw, offer)
    for _ in range(8):
        model = result['mapping']
        if not (question := model.get('question')):
            return result
        result = view(raw, model, [question['id'], 0])
    raise AssertionError('Worksheet review did not reach a balance or an actionable hold.')


class WorkbookScope(TestCase):
    def test_split_summary_and_charges_with_reversed_sheet_order(self):
        summary = tab(1, 'Billing summary', IDENTITY + [('Billing period: 2025-02',)] + SUMMARY)
        charges = tab(3, 'Line items', IDENTITY + [('Billing period', '2025-02')] + CHARGES)
        scope = SheetScope([[], summary, tab(2, 'Empty', []), charges], Statement.field)
        self.assertEqual([(w['sheet'], w['invoiceSource'], w['currencySource']) for w in scope.witnesses],
                         [('Billing summary', 'Sheet 1 · B1', 'Sheet 1 · B2'),
                          ('Line items', 'Sheet 3 · B1', 'Sheet 3 · B2')])
        self.assertTrue(scope.identity_repeat('invoice', charges[1][1]))
        self.assertFalse(scope.identity_repeat('invoice', Cell('QN-482', 'Sheet 3 · B5')))
        self.assertTrue(scope.same_sheet('Sheet 3 · B1', 'Sheet 3 · B5'))
        self.assertFalse(scope.same_sheet('Sheet 1 · B1', 'Sheet 3 · B1'))
        self.assertFalse(scope.same_sheet('Sheet 1', 'Sheet 1'))
        self.assertEqual(charges[5][1], Cell('24.00', 'Sheet 3 · B5'))

    def test_identifying_tab_title_and_equal_total_supply_no_scope(self):
        charges = tab(1, 'Charges', IDENTITY + CHARGES)
        for identifying, missing in ((IDENTITY[:1], 'currency'), (IDENTITY[1:], 'invoice number')):
            summary = tab(2, 'QN-482 USD', identifying + SUMMARY)
            with self.subTest(missing=missing), self.assertRaisesRegex(Invalid, rf'Sheet 2.*{missing}'):
                SheetScope([charges, summary], Statement.field)

    def test_conflicts_are_specific_to_original_cells(self):
        for label, primary, secondary, reason in (
            ('Invoice number', 'QN-482', 'QN-483', 'invoice numbers'),
            ('Invoice number', 'QN-482', 'qn-482', 'invoice numbers'),
            ('Currency', 'USD', 'EUR', 'currencies'),
            ('Account number', 'AC-42', 'AC-43', 'account numbers'),
            ('Billing period', '2025-02', '2025-03', 'billing periods'),
            ('Supplier', 'Abbey Networks', 'Aspen Networks', 'issuers'),
            ('Bill To', 'Tern Company', 'Harbor Company', 'billed customers'),
            ('Dispute status', 'No', 'Open', 'invoice statuses'),
        ):
            headers = [pair for pair in IDENTITY if pair[0] != label]
            a = tab(1, 'Charges', [(label, primary)] + headers + CHARGES)
            b = tab(2, 'Summary', [(label, secondary)] + headers + SUMMARY)
            with self.subTest(label=label), self.assertRaisesRegex(Invalid, rf'Sheet 1 · B1 and Sheet 2 · B1.*{reason}'):
                SheetScope([a, b], Statement.field)

    def test_same_sheet_repeated_identity_stays_held(self):
        charges = tab(1, 'Charges', IDENTITY + CHARGES)
        summary = tab(2, 'Summary', IDENTITY + IDENTITY[:1] + SUMMARY)
        with self.assertRaisesRegex(Invalid, 'Sheet 2 · B3.*one printed value'):
            SheetScope([charges, summary], Statement.field)

    def test_one_explicit_allocation_links_to_sheet_and_receipt_cells(self):
        register = tab(1, 'Payment register', [RECEIPT_HEADER, RECEIPT])
        charges = tab(2, 'Charges', IDENTITY + CHARGES)
        summary = tab(3, 'Summary', IDENTITY + SUMMARY)
        scope = SheetScope([register, charges, summary], Statement.field)
        self.assertEqual(list(scope.applied_receipts), ['Sheet 1 · D2'])
        evidence = scope.applied_receipts['Sheet 1 · D2']
        self.assertEqual((evidence['receipt'], evidence['receiptSource']), ('R-481', 'Sheet 1 · A2'))
        self.assertEqual((evidence['invoice'], evidence['invoiceSource']), ('QN-482', 'Sheet 1 · B2'))
        self.assertEqual((evidence['currency'], evidence['currencySource']), ('USD', 'Sheet 1 · C2'))
        self.assertEqual((evidence['amount'], evidence['amountSource']), ('7.00', 'Sheet 1 · D2'))

    def test_gross_split_pending_and_foreign_receipts_stay_held(self):
        charges = tab(1, 'Charges', IDENTITY + CHARGES)
        summary = tab(2, 'Summary', IDENTITY + SUMMARY)
        for rows, reason in (
            ([RECEIPT_HEADER[:3] + ('Receipt Amount',), RECEIPT], 'amount applied'),
            ([RECEIPT_HEADER, RECEIPT, ('R-482', 'QN-482', 'USD', '7.00')], 'More than one receipt'),
            ([RECEIPT_HEADER, (), RECEIPT], 'complete applied allocation'),
            ([RECEIPT_HEADER + ('Payment status',), RECEIPT + ('Pending',)], 'marked pending'),
            ([RECEIPT_HEADER, ('R-481', 'QN-483', 'USD', '7.00')], 'different invoice numbers'),
            ([RECEIPT_HEADER, ('R-481', 'QN-482', 'CAD', '7.00')], 'different currencies'),
        ):
            with self.subTest(rows=rows), self.assertRaisesRegex(Invalid, reason):
                SheetScope([charges, summary, tab(3, 'Payment register', rows)], Statement.field)

    def test_check_duplicate_total_once_and_withdraw_when_sheet_link_changes(self):
        charges = ('Operations ledger', IDENTITY + CHARGES + SUMMARY[:1])
        summary = ('Accounting register', IDENTITY + SUMMARY)
        for ordered in ((charges, summary), (summary, charges)):
            raw = workbook(*ordered)
            result = answer_roles(raw)
            self.assertTrue(result['trust']['checkedBalance'])
            self.assertEqual(result['due'], '24')
            self.assertEqual(result['normalized']['charges'], 1)
            accepted = result['mapping']['taught']
            link = next(answer for answer in accepted if answer['role'] == 'sheet_scope')
            editing = view(raw, result['mapping'], [-1, link['id']])
            self.assertFalse(editing['trust']['checkedBalance'])
            declined = view(raw, editing['mapping'], [link['id'], -1])
            self.assertFalse(declined['trust']['checkedBalance'])
            self.assertEqual({answer['role'] for answer in declined['mapping']['taught'] if not answer['deferred']},
                             {'section', 'amount'})
        for title in ('Draft Charges', 'Previous period', 'Amounts in cents', 'Paid in full', 'No payment due',
                      'Payment on hold', 'Debt forgiven', 'Duplicate Charges', 'Charge waived',
                      'Amount in hundreds', 'Preliminary Summary', 'Fictitious Invoice'):
            raw = workbook((title, charges[1]), summary)
            value = view(raw)
            self.assertFalse(value['trust']['checkedBalance'])
            if 'inspectOffer' in value:
                self.assertIn('worksheet name limits', answer_roles(raw)['mapping']['reason'])
            else:
                self.assertIn('sheet title', value['items'][0]['error'])

    def test_conflicting_control_and_unmapped_charge_remain_held(self):
        charges = ('Charges', IDENTITY + CHARGES + SUMMARY[:1])
        for body, reason in (
            ([('Invoice total', '24.01'), SUMMARY[1]], 'differs'),
            (SUMMARY + [('Unexplained sundry', '0.01')], 'itemized'),
        ):
            raw = workbook(charges, ('Summary', IDENTITY + body))
            result = answer_roles(raw)
            self.assertFalse(result['trust']['checkedBalance'])
            self.assertIn(reason, result['mapping']['reason'])

    def test_unscoped_controls_have_no_older_offer_or_checked_balance(self):
        for item_table in (CHARGES, [('Invoice number', 'Service', 'Line amount'), ('QN-482', 'Compute', '24')]):
            raw = workbook(('Charges', IDENTITY + item_table), ('Summary', SUMMARY))
            offer = view(raw)
            self.assertFalse(offer['trust']['checkedBalance'])
            self.assertNotIn('mapOffer', offer)
            self.assertIn('invoice number and currency', answer_roles(raw)['mapping']['reason'])
        raw = workbook(('Charges', IDENTITY + CHARGES + [('Invoice total', '24'), ('Amount due', '17')]),
                       ('Receipts', [RECEIPT_HEADER[:3] + ('Payment Amount',), RECEIPT]))
        self.assertFalse(view(raw)['trust']['checkedBalance'])
        self.assertIn('amount applied', answer_roles(raw)['mapping']['reason'])
        summary = ('Summary', IDENTITY + [('Invoice subtotal', '24'), ('Opening balance', '3'),
                   ('Payments received', '7'), ('Amount due', '20')])
        for identity in ([], IDENTITY[:1]):
            charges = ('Charges', identity + [('Line ID', 'Description', 'Quantity', 'Unit price', 'Line amount'),
                       ('L-72', 'Compute', '2', '12', '24')])
            self.assertFalse(view(workbook(summary, charges))['trust']['checkedBalance'])

    def test_conflicting_repeat_holds_before_offering_the_link(self):
        raw = workbook(('Charges', IDENTITY + CHARGES + SUMMARY[:1]),
                       ('Summary', IDENTITY + [('Invoice total', '25'), ('Amount due', '24')]))
        opened = view(raw, view(raw)['inspectOffer'])['mapping']
        self.assertEqual(opened['stage'], 'hold')
        self.assertNotIn('question', opened)
        self.assertIn('Sheet 2 · B3. The printed invoice total differs from Sheet 1 · B5', opened['reason'])

    def test_final_invoice_and_narrow_status_and_remittance_headings(self):
        charges = ('Usage detail', IDENTITY + [('Invoice status', 'Issued')] + CHARGES)
        summary = ('Invoice Summary', IDENTITY + [('Document status', 'Final'), ('Invoice total', '24.00'),
                   ('Receipt reference', 'R-481'), ('Payment received', '(7.00)'), ('Amount due', '17.00')])
        register = ('Payment advice', [
            ('Remittance reference', 'Invoice number', 'Payment currency', 'Amount allocated', 'Payment status'),
            ('R-481', 'QN-482', 'USD', '7,00', 'Posted'),
        ])
        raw = workbook(charges, summary, register)
        view_at_receipt = answer_roles(raw)['mapping']
        receipt = next(i for i, row in enumerate(view_at_receipt['rows']) if row[0] == 'receipt')
        self.assertEqual(view(raw, view_at_receipt, [receipt])['due'], '17')
        for label, word in (('Invoice status', 'Draft'), ('Dispute status', 'Not  disclosed.')):
            raw = workbook(charges, (summary[0], summary[1][:2] + [(label, word)] + summary[1][3:]), register)
            self.assertFalse(answer_roles(raw)['trust']['checkedBalance'])

    def test_existing_receipt_id_alias_still_requires_evidence_for_new_sheet_link(self):
        raw = workbook(('Charges', IDENTITY + CHARGES), ('Summary', IDENTITY + [
            ('Invoice total','24'), ('Receipt ID','R-481'), ('Payment received','(7.00)'), ('Amount due','17')]))
        result = answer_roles(raw)
        self.assertTrue(result['mapping']['lesson']['requiresRemittance'])
        with self.assertRaises(ValueError):
            view(raw, result['mapping'], [0])

    def test_workbook_display_layers_cannot_hide_a_qualification(self):
        raw = workbook(('Charges', IDENTITY + CHARGES), ('Summary', IDENTITY + SUMMARY))
        for added_part in ('header', 'comments'):
            mutated = BytesIO()
            with ZipFile(BytesIO(raw)) as original, ZipFile(mutated, 'w') as output:
                for name in original.namelist():
                    xml = original.read(name)
                    if added_part == 'header' and name == 'xl/worksheets/sheet2.xml':
                        xml = xml.replace(b'</worksheet>',
                            b'<headerFooter><oddFooter>Invoice void</oddFooter></headerFooter></worksheet>')
                    output.writestr(name, xml)
                if added_part == 'comments':
                    output.writestr('xl/comments1.xml', '<comments/>')
            with self.subTest(added_part=added_part):
                outcome = view(mutated.getvalue())
                self.assertFalse(outcome['trust']['checkedBalance'])
                self.assertNotIn('inspectOffer', outcome)

    def test_in_workbook_receipt_corroborates_the_one_signed_deduction(self):
        charges = ('Charges', IDENTITY + CHARGES)
        summary = ('Summary', IDENTITY + SUMMARY[:1] + [
            ('Receipt reference', 'R-481'), ('Payment received', '(7.00)'), ('Amount due', '17.00')])
        raw = workbook(('Remittance', [RECEIPT_HEADER, RECEIPT]), summary, charges)
        review = answer_roles(raw)
        self.assertFalse(review['trust']['checkedBalance'])
        model = review['mapping']
        self.assertEqual(model['stage'], 'receipt')
        receipt = next(i for i, row in enumerate(model['rows']) if row[0] == 'receipt')
        result = view(raw, model, [receipt])
        self.assertTrue(result['trust']['checkedBalance'])
        self.assertEqual(result['due'], '17')
        self.assertEqual(result['normalized']['payment'], '7')
        self.assertIn(['paid', 'Sheet 2 · B5', '(7.00)', 'Payment received'], result['mapping']['rows'])
        for changed in (('R-482', *RECEIPT[1:]), (*RECEIPT[:3], '7.01')):
            raw = workbook(('Remittance', [RECEIPT_HEADER, changed]), summary, charges)
            review = answer_roles(raw)
            if review['mapping']['stage'] == 'receipt':
                review = view(raw, review['mapping'], [receipt])
            self.assertFalse(review['trust']['checkedBalance'])
