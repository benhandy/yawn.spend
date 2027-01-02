"""Synthetic Excel text, including values-only exports using the str type."""
from unittest import TestCase

from evidence import tables
from test_tables import workbook


SHEET = 'xl/worksheets/sheet1.xml'
TEXT = '<c t="str"><v>Amount</v></c>'
ROW = f'<row>{TEXT}</row>'


def worksheet(rows, suffix='', prefix=''):
    return workbook('', extra={SHEET: f'<worksheet>{prefix}<sheetData>{rows}</sheetData>'
                                     f'{suffix}</worksheet>'})


class TextCells(TestCase):
    def test_prefixed_plain_text_sparse_and_repeated_headings(self):
        header = '<x:row><x:c t="str"><x:v>Amount</x:v></x:c></x:row>'
        xml = ('<x:worksheet xmlns:x="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
               f'<x:sheetData>{header}<x:row r="3"><x:c t="str"><x:v>001.230</x:v></x:c>'
               '<x:c t="str"/><x:c r="D3" t="str"><x:v/></x:c><x:c><x:v>1.230</x:v></x:c>'
               f'</x:row>{header}</x:sheetData></x:worksheet>')
        rows = tables.read(workbook('', extra={SHEET: xml}))[1][1]
        self.assertEqual(rows, [(1, ['Amount']), (3, ['001.230', '', '', '', '1.230']),
                                (4, ['Amount'])])
        self.assertIs(type(rows[1][1][0]), str)
        self.assertIsInstance(rows[1][1][-1], tables.SheetNumber)

    def test_never_trust_cached_text_or_dangling_calculation_evidence(self):
        for formula in ('<f>SUM(B1:B3)</f>', '<f t="shared" si="0"/>', '<f t="array"/>'):
            with self.subTest(formula=formula), self.assertRaisesRegex(tables.Invalid, 'formulas'):
                tables.read(workbook(ROW.replace('<v>', formula + '<v>')))
        for extra in ({'xl/calcChain.xml': '<calcChain><c r="A1"/></calcChain>'},
                      {'xl/tables/table1.xml': '<table><calculatedColumnFormula>1</calculatedColumnFormula></table>'}):
            with self.assertRaisesRegex(tables.Invalid, 'formulas'):
                tables.read(workbook(ROW, extra=extra))

    def test_invalid_shapes_do_not_blame_formulas_or_echo_contents(self):
        for cell in ('<c t="str">private</c>', '<c t="unsupported"><v>private</v></c>',
                     '<c t="str"><v>1<t>private</t></v></c>', '<c t="str"><v>1</v>private</c>',
                     '<c t="str"><v>1</v><v>private</v></c>', '<c t="str"><is><t>private</t></is></c>'):
            with self.subTest(cell=cell), self.assertRaises(tables.Invalid) as caught:
                tables.read(workbook(f'<row>{cell}</row>'))
            self.assertEqual(str(caught.exception), tables.CELL)
            self.assertNotIn('formula', str(caught.exception))

    def test_all_text_encodings_share_run_order_and_validation(self):
        for body, expected in [
                ('<t>-12,50</t>', '-12,50'),
                ('<r><rPr><b/></rPr><t>Net </t></r><r><t>amount</t></r>', 'Net amount'),
                ('<r><t> =</t></r><r><t>1</t></r>', None),
                ('<t>1</t><r><t>00</t></r>', None),
                ('<r><t>1</t><t>00</t></r>', None), ('<t>1<a/>00</t>', None),
                ('<r><t>_x00</t></r><r><t>3D_1</t></r>', None)]:
            for raw in (workbook(f'<row><c t="inlineStr"><is>{body}</is></c></row>'),
                        workbook('<row><c t="s"><v>0</v></c></row>',
                                 strings=f'<sst><si>{body}</si></sst>')):
                with self.subTest(body=body):
                    if expected is None:
                        with self.assertRaises(tables.Invalid):
                            tables.read(raw)
                    else:
                        self.assertEqual(tables.read(raw)[1][1], [(1, [expected])])
        for value in ('=1', ' @SUM(1)', '_x003D_1', 'x' * 4097, '1\u202e00'):
            with self.assertRaises(tables.Invalid):
                tables.read(workbook(ROW.replace('Amount', value)))

    def test_merged_anchor_preserved_without_inventing_or_concealing_values(self):
        merge = '<mergeCells><mergeCell ref="A1:C1"/></mergeCells>'
        self.assertEqual(tables.read(worksheet(ROW, merge))[1][1], [(1, ['Amount'])])
        for raw in (worksheet(ROW.replace('</row>', '<c r="C1"><v>90</v></c></row>'), merge),
                    worksheet(ROW, merge + merge), worksheet(ROW, merge.replace('C1', 'C2'))):
            with self.assertRaisesRegex(tables.Invalid, 'Unmerge'):
                tables.read(raw)

    def test_hidden_or_unlinked_evidence_blocks_the_whole_workbook(self):
        for raw in (worksheet(ROW.replace('<row>', '<row hidden="true">')),
                    worksheet(ROW, prefix='<cols><col min="1" max="1" hidden="1"/></cols>'),
                    worksheet(ROW, prefix='<sheetFormatPr zeroHeight="1"/>'),
                    workbook(ROW, extra={'xl/workbook.xml': '<workbook><sheets>'
                                         '<sheet state="veryHidden"/></sheets></workbook>'})):
            with self.assertRaisesRegex(tables.Invalid, 'Unhide'):
                tables.read(raw)
        orphan = '<worksheet><sheetData><row><c><v>99</v></c></row></sheetData></worksheet>'
        with self.assertRaisesRegex(tables.Invalid, 'workbook links'):
            tables.read(workbook(ROW, extra={'xl/worksheets/orphan.xml': orphan}))

    def test_relationships_cannot_substitute_a_different_text_table_or_tab_type(self):
        rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
        links = (f'<Relationships><Relationship Id="a" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/>'
                 f'<Relationship Id="b" Type="{rel}/worksheet" Target="/xl/worksheets/sheet2.xml"/>'
                 f'<Relationship Id="c" Type="{rel}/sharedStrings" Target="sharedStrings.xml"/></Relationships>')

        def read(xml):
            return tables.read(workbook('<row><c t="s"><v>0</v></c></row>',
                                        extra={'xl/_rels/workbook.xml.rels': xml}))

        self.assertEqual(read(links)[1][1], [(1, ['Cost'])])
        for bad in (links.replace('sharedStrings.xml', 'other.xml'),
                    links.replace('/worksheet"', '/theme"')):
            with self.assertRaises(tables.Invalid):
                read(bad)

    def test_literal_style_and_display_guards(self):
        for raw in (worksheet(ROW.replace('<c ', '<c s="99" ')),
                    worksheet(ROW.replace('<row>', '<row ht="0" customHeight="1">')),
                    worksheet(ROW,prefix='<cols><col min="1" max="1" width="0"/></cols>'),
                    worksheet('<row><c t="d"><v>55</v></c></row>')):
            with self.assertRaises(tables.Invalid):
                tables.read(raw)

    def test_unused_number_format_never_hides_or_scales_values(self):
        from test_numeric_styles import sheet
        for code in (';;;', '0%'):
            for cell in ('<c t="str" s="1"><v>50</v></c>',
                         '<c t="inlineStr" s="1"><is><t>50</t></is></c>'):
                with self.assertRaises(tables.Invalid):
                    tables.read(sheet(code, row=f'<row>{cell}</row>'))
