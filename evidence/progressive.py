"""Source-backed review of bounded regions in a stalled local attachment."""
from dataclasses import dataclass
import re

from . import charges, map_grid as grid, map_terms, remittance, row_recovery, sheet_scope, teach, teach_columns, teach_source
from .charges import require
from .ingest import check
from .teach_source import Cell

FIRST_QUESTION = 1000
MAX_MOVES = 40
_NUMBER = re.compile(r'(?:[A-Z]{3} |[$€£])?[-(]?[0-9][0-9.,]*(?:\))?')
_LABEL = re.compile(r'[^\W\d_][\w /().&-]{0,63}')
_BRANCH = re.compile(r'(?:(?:[A-Za-z][A-Za-z-]* ){0,3}(?:branch|division|location|schedule|services|section)|'
                     r'(?:branch|division|location|schedule|section) [A-Za-z][A-Za-z0-9 -]{0,20})', re.I)
_UNSAFE_HEADER = re.compile(r'budget|projected|forecast|estimat|optional|earlier|future|draft|prior|pending|'
                            r'reference|original|proforma|unbill|free|prepay|discount|adjust|tax|credit|'
                            r'receipt|payment|outstand|balance|quantity|count|unit|price|rate|%',
                            re.I)
_CUSTOM_AMOUNT = re.compile(r'(?:agreed|actual|agreed line|current work|invoiced work|posted|'
                            r'billed work|billable|extended|service|line|work|net|metered) '
                            r'(?:cost|charge|amount|fee|value|extension)', re.I)
_STATUS = {
    'invoice not disputed': 'context', 'no dispute reported': 'context',
    'prior dispute settled in full': 'context', 'invoice disputed': 'dispute',
    'open dispute': 'dispute',
}
_WORKSHEET_TITLE = re.compile(
    r'(?:billing|invoice|service|usage|charge|cost|line|work) (?:detail|details|summary|items|lines|charges)|'
    r'(?:payment|receipt|remittance|allocation) (?:advice|detail|details|register|records|allocations)|'
    r'allocations|remittances?', re.I)


def _first(row):
    return next(iter(row.values()))


def _known(label):
    name = grid._NAME(label)
    aliases = {
        'code': 'sku', 'linetotal': 'amount',
        'netline': 'amount', 'spend': 'amount', 'test': 'service',
    }
    words = ' '.join(label.lower().split())
    if words in ('list price (reference)', 'list rate (reference)'):
        return 'list_price'
    if re.fullmatch(r'(?:branch|shift|monthly|weekly|daily|session|run|work|service) (?:cost|charge|fee|spend)', words):
        return 'amount'
    return aliases.get(name) or teach_columns._role(words)


def _numeric(cell):
    return bool(_NUMBER.fullmatch(cell.text))


def _row_number(cell):
    digits = re.findall(r'[0-9]+', cell.source)
    return int(digits[0] if cell.source.startswith('Line ') else digits[-1])



def _column_choices(row, records):
    """Treat a heading choice as a role assertion, never as a financial value."""
    roles = {}
    description = []
    amounts = []
    for column, cell in row.items():
        label = cell.text
        role = _known(label)
        data = [record[column] for record in records]
        is_value = all(_numeric(value) for value in data)
        if role == 'service':
            if is_value or 'service' in roles:
                return None
            roles['service'] = column
        elif role in ('amount', 'priced') or grid._NAME(label) == 'total':
            if not is_value:
                return None
            amounts.append(column)
        elif role in teach_columns._ROLES:
            if role in roles:
                return None
            roles[role] = column
        elif is_value and _CUSTOM_AMOUNT.fullmatch(label) and not map_terms.qualified(label):
            if teach._RESTRICTION.search(charges.key(label)) or teach.field(label):
                return None
            amounts.append(column)
        elif not any(_numeric(value) for value in data) and _LABEL.fullmatch(label):
            if _UNSAFE_HEADER.search(label) or teach.field(label) or map_terms.qualified(label):
                return None
            description.append(column)
        else:
            return None
    if 'service' not in roles and len(description) == 1:
        roles['service'] = description.pop()
    if description or 'service' not in roles or not amounts:
        return None
    # Two competing money columns cannot be known duplicates or omitted
    # alternatives. Users can inspect them, but only a fully typed table checks.
    priced = {'qty', 'rate'} <= roles.keys()
    if priced != bool(roles.keys() & {'qty', 'rate'}) or 'unit' in roles and not priced:
        return None
    if priced:
        quantity = teach_columns.duration(row[roles['qty']].text)
        rate = teach_columns.duration(row[roles['rate']].text)
        if rate and quantity != rate and (quantity or 'unit' not in roles):
            return None
    elif any(_known(row[j].text) in ('priced', None) for j in amounts):
        return None
    return roles, amounts


@dataclass
class Section:
    heading: dict
    records: list
    caption: Cell | None
    roles: dict
    amounts: list

    @property
    def source(self):
        return _first(self.heading).source

    def excerpt(self):
        return dict(source=self.source, columns=[c.text for c in self.heading.values()],
                    records=[[c.text for c in row.values()] for row in self.records],
                    locations=[[c.source for c in row.values()] for row in self.records])

    def questions(self, number):
        source = self.excerpt()
        title = self.caption.text if self.caption else 'Service table'
        if self.caption:
            source = dict(source, source=self.caption.source)
        columns = list(self.heading)
        yield dict(source, id=number, role='section', label=title,
                   title='What does this section contain?',
                   detail='Confirm only if all these rows belong to the current invoice.',
                   options=[dict(label='Current service charges')])
        yield dict(self.excerpt(), id=number+1, requires=number, role='amount', label=title,
                   title='Which column shows the full line charge?',
                   detail='Select the final cost for each row. Quantity, rates and reference prices have separate roles.',
                   options=[dict(label=self.heading[column].text, column=columns.index(column))
                            for column in self.amounts])


def _sections(pages):
    for page in pages:
        for part in teach_source.sections(page):
            for index, heading in enumerate(part):
                if not 2 <= len(heading) <= len(teach_columns._ROLES):
                    continue
                if any(not _LABEL.fullmatch(c.text) or _numeric(c) for c in heading.values()):
                    continue
                records = []
                for row in part[index+1:]:
                    if row.keys() != heading.keys() or not any(_numeric(c) for c in row.values()):
                        break
                    label = _first(row).text
                    if teach.field(label) in grid._SINGLE | {'receipt', 'section_total'} or row_recovery.role(label):
                        break
                    records.append(row)
                if not records:
                    continue
                fields = _column_choices(heading, records)
                if not fields:
                    continue
                preceding = part[index-1] if index else {}
                caption = _first(preceding) if len(preceding) == 1 else None
                if not (caption and _BRANCH.fullmatch(caption.text)
                        and map_terms._caption_safe(caption.text)
                        and not teach._QUALIFIER.search(charges.key(caption.text))
                        and not teach._RESTRICTION.search(charges.key(caption.text))
                        and not map_terms.qualified(caption.text)
                        and not re.fullmatch(r'Sheet [0-9]+', caption.source)):
                    caption = None
                yield Section(heading, records, caption, *fields)


def _controls(pages):
    """Track printed witnesses without treating their amounts as new charges."""
    for page in pages:
        for row in page:
            if len(row) != 2:
                continue
            label, value = row.values()
            role = Statement.field(label.text)
            if role in grid._CONTROL and _numeric(value):
                yield label, value, role


def _control_question(label, value, role, number):
    if role == 'credit' and grid._NAME(label.text) in ('credit', 'credits', 'accountcredit', 'servicecredit'):
        if re.search('[1-9]', value.text) and not value.text.startswith(('-', '(')):
            return dict(id=number, source=label.source, label=label.text, value=value.text,
                        valueSource=value.source, role='credit', title='Does this credit reduce new charges?',
                        detail='Confirm only if this is a deduction on this bill. The printed total still has to agree.',
                        options=[dict(label='Deduct this credit')])
    if role == 'opening':
        return dict(id=number, source=label.source, label=label.text, value=value.text,
                    valueSource=value.source, role='opening', title='Does this balance come from earlier bills?',
                    detail='An opening balance carries forward. It does not count as new spending.',
                    options=[dict(label='Use as an opening balance')])
    return None


def _recovery_rows(pages, occupied):
    """Find standalone two-cell witnesses. No arbitrary role or amount is accepted."""
    for page in pages:
        scope = {'invoice': [], 'currency': [], 'period': []}
        for row in page:
            if len(row) == 2:
                label, value = row.values()
                meaning = teach.field(label.text)
                if meaning in scope:
                    scope[meaning].append(dict(role=meaning, label=label.text, source=value.source, value=value.text))
        witnesses = [entries[0] for entries in scope.values() if len(entries) == 1]
        for index, row in enumerate(page):
            if len(row) != 2:
                continue
            label, value = row.values()
            role = row_recovery.role(label.text)
            if not role or Statement.field(label.text) or not _numeric(value):
                continue
            if label.source in occupied or value.source in occupied:
                continue
            context = []
            for adjacent in page[max(0, index-2):index]:
                first = _first(adjacent)
                if len(adjacent) == 1 or teach.field(first.text) in grid._SCOPE:
                    context.extend(dict(source=cell.source, value=cell.text) for cell in adjacent.values())
            yield label, value, role, context[-3:], witnesses


class Statement(teach.Statement):
    """Reuse strict coverage, scope, payment and settlement after the questions."""

    inline_receipt = re.compile(r'(?i:receipt) ((?:R|RC|RCPT|REF|PAY)-[A-Za-z0-9]{4,16}) '
                                r'(?i:for invoice) ([A-Za-z0-9._-]+)')

    def __init__(self, pages, sections, decisions, questions, workbook_scope=None):
        super().__init__(pages)
        self.selected_headings = {}
        self.selected_captions = set()
        self.confirmed_costs = set()
        self.recovered = {q['source']: q for q in questions.values()
                          if q.get('recovery') and decisions.get(q['id']) == 0}
        self.pending_payment = None
        self.workbook_scope = workbook_scope
        self._control_sources = {}
        self.total_witnesses = {}
        self.invoice_pages = set()
        self.currency_pages = set()
        self.sequence_names = {}
        self.confirmed_credits = {q['source']: q['valueSource'] for q in questions.values()
                                  if q['role'] == 'credit' and decisions[q['id']] == 0}
        for offset, section in enumerate(sections):
            choice = decisions[FIRST_QUESTION+2*offset+1]
            self.selected_headings[section.source] = dict(section.roles, amount=section.amounts[choice])
            self.confirmed_costs.add(section.heading[section.amounts[choice]].source)
            if section.caption:
                self.selected_captions.add(section.caption.source)

    def identity(self, role, cell, label, repeat=False):
        from_sheet = self.workbook_scope and self.workbook_scope.identity_repeat(role, cell)
        super().identity(role, cell, label, repeat or from_sheet)
        if role == 'invoice':
            self.invoice_pages.add(self.tab)
        elif role == 'currency':
            self.currency_pages.add(self.tab)

    def has_schedule_scope(self, schedule):
        if self.workbook_scope and schedule['sheet'] in self.invoice_pages & self.currency_pages:
            return True
        return super().has_schedule_scope(schedule)

    def reference_receipts_compatible(self):
        if not self.workbook_scope or self.reference is None:
            return False
        receipts = [row for row in self.rows if row[0] == 'receipt']
        if len(receipts) != 1:
            return False
        allocation = self.workbook_scope.applied_receipts.get(receipts[0][1])
        require(allocation and allocation['receipt'] == self.reference.text,
                f'{self.reference.source}. The remittance sheet must name receipt {self.reference.text}. '
                'Ask for the exact receipt and its applied amount.')
        return True

    def pair(self, label, value, role):
        if self.workbook_scope and role in sheet_scope.REPEATED_CONTROLS:
            previous = self._control_sources.setdefault(role, [])
            require(not any(self.workbook_scope.same_sheet(source, value.source) for source in previous),
                    f'{value.source}. This sheet prints more than one {label.text.lower()}. Ask for one final figure.')
            if previous:
                self.mark(label, 'header')
                self.finish_section()
                self.emit(value, 'witness', label.text)
                self.total_witnesses[value.source] = previous[0]
                previous.append(value.source)
                return
            previous.append(value.source)
        return super().pair(label, value, role)

    def defer_unreferenced_payment(self, heading, value):
        if not remittance.supports_payment_label(heading.text, signed='-' in value.text or '(' in value.text):
            return False
        self.pending_payment = value.source
        return True

    def service(self, row):
        column = self.active['fields']['service']
        if column in row:
            require(not map_terms.noncurrent(row[column].text),
                    f'{row[column].source}. Ask whether this line belongs to the current invoice.')
        return super().service(row)

    def check_source_scope(self):
        """A section heading cannot attach an unrelated worksheet to this invoice."""
        pages = {cell.source: index for index, page in enumerate(self.pages)
                 for row in page for cell in row.values()}
        inline_controls = grid._CONTROL | {'section_total', 'item', 'list_price', 'qty', 'rate', 'witness'}
        for role, source, _, _, reference in self.rows:
            if role in inline_controls:
                require(pages[source] in self.invoice_pages & self.currency_pages,
                        f'{source}. Ask for the invoice number and currency on this worksheet.')
            if role == 'receipt' and self.workbook_scope:
                allocation = self.workbook_scope.applied_receipts.get(source)
                require(allocation and allocation['invoice'] == self.scope['invoice']
                        and allocation['currency'] == self.scope['currency'],
                        f'{source}. Ask for an explicit applied allocation with its receipt, invoice and currency.')
            elif role == 'receipt' and pages[source] not in self.invoice_pages & self.currency_pages:
                require(reference == self.scope['invoice'] and pages[source] in self.currency_pages,
                        f'{source}. Confirm this worksheet names the invoice and the receipt currency.')

    def heading(self, row):
        return self.selected_headings.get(_first(row).source) or super().heading(row)

    def ask(self, role, cell, title, detail, action, **extras):
        confirmed_amount = role == 'amount' and cell.source in self.confirmed_costs
        confirmed_credit = role == 'credit' and cell.source in self.confirmed_credits
        if confirmed_amount or confirmed_credit:
            return
        super().ask(role, cell, title, detail, action, **extras)

    def prepare(self, rows, amounts):
        super().prepare(rows, amounts)
        if self.total_witnesses:
            printed = {row[1]: amounts[index] for index, row in enumerate(rows) if index in amounts}
            for index, row in enumerate(rows):
                if first := self.total_witnesses.get(row[1]):
                    require(printed[row[1]] == printed[first],
                            f'{row[1]}. The printed {row[3].lower()} differs from {first}. Request one consistent invoice.')
                    rows[index] = ['context', *row[1:]]
        credits = self.confirmed_credits.values()
        for index, row in enumerate(rows):
            role, source, value, label, ref = row
            if role == 'credit' and source in credits and amounts[index] > 0:
                rows[index] = [role, source, value, 'Credit applied', ref]

    def validate_descriptions(self):
        # A consistent A, B, C sequence is a printed line discriminator.
        # Never strip a single multiplier-like letter on its own. Preserve
        # original descriptions for duplicate checks and financial output.
        series = {}
        for table in self.schedules:
            for source, name in zip(table['items'], table['names']):
                match = re.fullmatch(r'([A-Za-z][A-Za-z -]{1,70}) ([A-Z])', name)
                if match:
                    series.setdefault(match[1], []).append((source, match[2]))
        for name, entries in series.items():
            printed = ''.join(letter for _, letter in entries)
            if len(printed) >= 3 and printed == 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[:len(printed)]:
                self.sequence_names.update((source, name) for source, _ in entries)
        super().validate_descriptions()

    def service_description(self, source, name):
        return self.sequence_names.get(source, name)

    @staticmethod
    def field(text):
        aliases = {
            'amountpaid': 'paid', 'paymentappliedtothisinvoice': 'invoice_paid',
            'paymentsappliedtothisinvoice': 'invoice_paid', 'paidonthisinvoice': 'invoice_paid',
            'amountpaidonthisinvoice': 'invoice_paid',
        }
        return aliases.get(grid._NAME(text)) or teach.field(text)

    @staticmethod
    def scoped_dispute(text, invoice):
        return (_STATUS.get(text.casefold().rstrip('.')) == 'dispute'
                or teach.Statement.scoped_dispute(text, invoice))

    def consume(self, row):
        first = _first(row)
        if self.workbook_scope:
            if first.source in self.workbook_scope.registers:
                self.finish_section()
                for cell in row.values():
                    self.emit(cell, 'context', 'Remittance headings')
                return
            if receipt := self.workbook_scope.register_rows.get(first.source):
                for role, fact in receipt.items():
                    cell = fact.cell
                    if role == 'currency':
                        self.identity('currency', cell, fact.label, True)
                    elif role != 'amount':
                        self.emit(cell, 'context', fact.label)
                reference = receipt['invoice'].value
                identifier = receipt['receipt'].value
                return self.emit(receipt['amount'].cell, 'receipt', f'Invoice {reference} · Receipt {identifier}', reference)
            if re.fullmatch(r'Sheet [1-9][0-9]*', first.source) and _WORKSHEET_TITLE.fullmatch(first.text):
                return self.mark(first, 'section')
        if choice := self.recovered.get(first.source):
            require(len(row) == 2 and not self.service_title and self.register is None, teach._STOP)
            value = list(row.values())[1]
            role = choice['role']
            require(value.source == choice['valueSource'] and row_recovery.role(first.text) == role, teach._STOP)
            if self.expect:
                require(role in self.expect, teach._STOP)
                self.expect = None
            if self.active and 'qty' in self.active['fields']:
                if list(row)[1] in {self.active['fields']['qty'], self.active['fields']['rate']}:
                    require(self.active['records'] and self._detached(first), teach._STOP)
            return self.pair(first, value, role)
        if first.source in self.selected_captions:
            self.finish_section()
            require(not self.expect and not self.service_title, teach._STOP)
            return self.emit(first, 'context', 'Confirmed service section')
        if len(row) == 1 and (role := _STATUS.get(first.text.casefold().rstrip('.'))):
            return self.emit(first, role)
        if len(row) == 2 and self.field(first.text) == 'reference':
            reference = list(row.values())[1]
            if (re.fullmatch(r'[A-Za-z]{1,8}[-_][A-Fa-f0-9]{4,24}', reference.text)
                    and map_terms.identifier('line_id', reference.text)
                    and not self.active and 'reference' not in self.scope and not self.expect):
                self.scope['reference'] = reference.text
                self.mark(first, 'header')
                return self.emit(reference, 'context', first.text)
        return super().consume(row)

class Review:
    def __init__(self, pages, *, check_sheets=False):
        self.pages = pages
        self.workbook_scope = None
        self.scope_error = None
        if check_sheets:
            try:
                self.workbook_scope = sheet_scope.SheetScope(pages, Statement.field)
            except charges.Invalid as exc:
                self.scope_error = str(exc)
        self.sections = list(_sections(pages))
        self.questions = {}
        if not 0 < len(self.sections) <= 6:
            return
        for offset, section in enumerate(self.sections):
            for question in section.questions(FIRST_QUESTION+2*offset):
                self.questions[question['id']] = question
        self.controls = list(_controls(pages))
        for label, value, role in self.controls:
            question = _control_question(label, value, role, FIRST_QUESTION + len(self.questions))
            if question:
                self.questions[question['id']] = question
        occupied = {cell.source for section in self.sections
                    for row in (section.heading, *section.records) for cell in row.values()}
        for label, value, role, context, scope in _recovery_rows(pages, occupied):
            number = FIRST_QUESTION + len(self.questions)
            self.questions[number] = row_recovery.question(number, label, value, role, context, scope)
        if self.workbook_scope and len(self.workbook_scope.witnesses) > 1:
            number = FIRST_QUESTION + len(self.questions)
            self.questions[number] = dict(
                id=number, role='sheet_scope', label='Worksheets for this invoice',
                source=self.workbook_scope.witnesses[0]['invoiceSource'],
                title='Do these sheets belong to this invoice?',
                detail='Compare the printed invoice number and currency on each sheet.',
                sheets=self.workbook_scope.witnesses, options=[dict(label='Review these sheets together')],
            )
        if len(self.questions) > 20:
            self.questions.clear()

    def available(self, decisions):
        for number, question in self.questions.items():
            # Declining a table leaves independent questions available.
            parent = question.get('requires')
            if number not in decisions and (parent is None or decisions.get(parent) == 0):
                return number
        return None

    def check_control_layout(self):
        """A notice or a control cannot end the positional meaning of nearby rates."""
        ends = {}
        heads = {section.source for section in self.sections}
        for section in self.sections:
            if 'qty' in section.roles:
                end = _first(section.records[-1]).source
                ends[end] = {section.roles['qty'], section.roles['rate']}
        if not ends:
            return
        recovered = {q['source']: q['role'] for q in self.questions.values() if q.get('recovery')}
        for page in self.pages:
            for part in teach_source.sections(page):
                rate_columns = set()
                previous_number = 0
                for row in part:
                    label = _first(row)
                    number = _row_number(label)
                    if (number > previous_number+1 or label.source in heads or
                            len(row) == 1 and grid._NAME(label.text) in
                            {'invoicesummary', 'accountsummary', 'settlement', 'summary', 'totals'}):
                        rate_columns = set()
                    if rate_columns and len(row) == 2 and (Statement.field(label.text) or
                            recovered.get(label.source)) in grid._CONTROL:
                        column = list(row)[1]
                        require(column not in rate_columns,
                                f'{row[column].source}. The amount is in a quantity or unit price column. '
                                'Ask for a separate invoice summary.')
                    if label.source in ends:
                        rate_columns = ends[label.source]
                    previous_number = number

    def coverage(self, decisions, plan=None):
        read = {}
        for page in self.pages:
            for row in page:
                if len(row) == 2:
                    label, value = row.values()
                    role = teach.field(label.text)
                    if role == 'currency' and value.text in charges.SUPPORTED or (
                            role == 'invoice' and map_terms.identifier('invoice', value.text)):
                        read[label.source] = 'header'
                        read[value.source] = role
        for offset, section in enumerate(self.sections):
            number = FIRST_QUESTION+2*offset
            if decisions.get(number) != 0:
                continue
            if section.caption:
                read[section.caption.source] = 'section'
            selected = decisions.get(number+1, -1)
            for row in [section.heading, *section.records]:
                if selected >= 0:
                    read[row[section.amounts[selected]].source] = 'amount'
                for role, column in section.roles.items():
                    read[row[column].source] = role
        for question in self.questions.values():
            if 'valueSource' in question and decisions.get(question['id']) == 0:
                read[question['source']] = 'header'
                read[question['valueSource']] = question['role']
        if plan is not None:
            read.update(plan.covered)
        return [dict(role=read.get(c.source, 'unknown'), source=c.source, value=c.text)
                for page in self.pages for row in page for c in row.values()]

    def build(self, decisions):
        require(len(decisions) == len(self.questions) and all(value >= 0 for value in decisions.values()),
                'There are unanswered questions. Reopen an answer or ask the issuer about the highlighted entries.')
        statement = Statement(self.pages, self.sections, decisions, self.questions, self.workbook_scope)
        try:
            for offset, section in enumerate(self.sections):
                option = decisions[FIRST_QUESTION+2*offset+1]
                require(len(section.amounts) == 1,
                        f'{section.source}. Ask what the other amount columns represent. No figures were released.')
                # The editable role is allowed to supply the heading, never
                # unidentified data columns or an unqualified numeric scale.
                column = section.amounts[option]
                if _known(section.heading[column].text) is None and grid._NAME(section.heading[column].text) != 'total':
                    require(any(role == 'subtotal' for _, _, role in self.controls),
                            f'{section.source}. Request a printed service subtotal to confirm the unfamiliar amount column.')
            self.check_control_layout()
            statement.build()
            statement.check_source_scope()
            return statement, None, None
        except charges.Invalid as exc:
            missing = next((c for c in statement.cells.values() if c.source not in statement.covered), None)
            reason = str(exc)
            if self.workbook_scope and missing and reason == teach._STOP:
                reason = f'{missing.source}. Ask what this entry does to the invoice. {reason}'
            return statement, reason, missing

    def apply(self, decisions, entry):
        check(type(entry) is list and len(entry) == 2 and all(type(v) is int for v in entry))
        number, option = entry
        check(number in self.questions and (number in decisions or number == self.available(decisions)))
        check(-1 <= option < len(self.questions[number]['options']))
        if decisions.get(number) != option:
            for dependent in self.questions.values():
                if dependent.get('requires') == number:
                    decisions.pop(dependent['id'], None)
        decisions[number] = option

    def history(self, decisions):
        items = []
        for number, option in decisions.items():
            question = self.questions[number]
            items.append(dict(id=number, role=question['role'], label=question['label'],
                              source=question['source'], deferred=option < 0,
                              action='Still unresolved' if option<0 else question['options'][option]['label']))
        return items
