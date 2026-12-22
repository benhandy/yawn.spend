"""Build a bounded, fully covered interpretation for a previously stalled statement.

No chosen cells are sent by value. Every question and its covered cells must
be reconstructed, in order, from the attachment before settlement can run.
"""
from datetime import date
from hashlib import sha256
import re

from . import charges, map_grid as grid, map_terms, normalize, remittance, tables, teach_columns, teach_source
from .charges import require

_STOP = 'Ask for an itemized, final statement with a single invoice number and currency.'
_LABEL = re.compile(r'[A-Z][A-Za-z]{1,30}(?: (?:&|[A-Z][A-Za-z]{0,30})){1,5}')
_QUALIFIER = re.compile(
    r'free|unbill|pending|suppress|tentative|estimate|reversal|debit|rebate|discount|gross|net|'
    r'account|excluded|prelim|subject|adjust|proforma|draft|unpaid|cancel|review|test|'
    r'disput|withhold|claim|reject|refus|owed|balance|bill|postpon|prepay|future|prior|'
    r'previous|credit|pay|transfer|prepaid|charge|withheld|price|commercial|zero|scale|'
    r'example|sample|quote|proposal|demo|pending|projected|doNot|partial|defer|supersed',re.I)
# A numeric reconciliation cannot make a qualification into a service or a title.
_RESTRICTION = re.compile(
    r'probono|noobligation|overstat|understat|double|faulty|unperformed|never|undelivered|notdelivered|'
    r'pastperiod|futureperiod|priorperiod|received|deferred|lapsed|disallow|obsolete|'
    r'withhold|hold|unauthori|unrendered|notprovided|incomplete|failed|denied|'
    r'terminat|litigat|collect(?:ed|ion|ab)|arbitrat|resciss|rescind|revok|protest|'
    r'forgiv|annul|expir|withdraw|withdrawn|nullif|replac|estimat|nonbinding|bindingarbitration|jurisdic|'
    r'court|debt|educational|fictional|simulat|training(?:copy|exercise)|duplicate|'
    r'cleared|repeated|twice|doublebill|rounded|decimal|ignored|outofperiod|exclusion|'
    r'alternativecost|disclaim|remitt|billed|billable|nocost|nocharge|donot|onhold|'
    r'thousands?|millions?|uncollect|negotiat|uncertain|supersed|prohibit|unsettled|'
    r'tentative|retract|overrid|withdraw|prelim|proposed|illustrat|waiv|revers')
_BILINGUAL = {'subtotal / subtotal':'subtotal','impuesto / tax':'tax','abono / credit':'credit',
              'total factura / invoice total':'total','pago / payment':'paid',
              'saldo pendiente / balance due':'due'}
_SECTION = re.compile(
    r'(?:service|usage|billing|charge|invoice|cost|payment|credit|tax|account|order|transaction)'
    r'(?:s| (?:summary|details?|items?|lines?|activity|charges|schedule|register))|'
    r'(?:professional|consulting|cloud|technical|network|managed|hosting|software) services|'
    r'(?:items|services|goods) supplied|(?:new|current) charges|receipts? register|'
    r'billing|base work|extras|(?:site )?visit [1-9][0-9]?|settlement|remittance|totals?|line items|'
    r'itemi[sz]ed (?:charges|services)|statement|summary|receipts|activity|monthly statement',re.I)
_FIELD = {'accountno':'account','accountnumber':'account','invoiceref':'invoice',
          'worksubtotal':'subtotal','currentservicesubtotal':'subtotal','grossservices':'subtotal',
          'chargesbeforetaxandcredit':'subtotal','totalinvoiced':'total','invoicevalue':'total',
          'totaldue':'due','currentinvoicetotal':'total','amountpayable':'due',
          'paymentamountreceived':'paid','servicestotal':'subtotal','sectionsubtotal':'section_total',
          'receiptref':'receipt','remittancereference':'receipt','paymentreference':'receipt',
          'orderreference':'reference','purchaseorder':'reference','purchaseordernumber':'reference',
          'ponumber':'reference','writtendispute':'status','disputestatus':'status',
          'paymentreceived':'paid','invoicedispute':'status','taxinvoice':'invoice'}

_FINAL_STATUS_HEADINGS = {'invoicestatus', 'documentstatus', 'billingstatus'}
_FINAL_STATUS_VALUES = {'final', 'issued', 'final invoice', 'invoice issued'}


def invoice_status(label, value):
    """Recognize a narrowly labelled finality field separately from disputes."""
    if grid._NAME(label) not in _FINAL_STATUS_HEADINGS:
        return None
    return 'final' if ' '.join(value.casefold().split()) in _FINAL_STATUS_VALUES else 'unknown'


def field(text):
    if text.lower() in ('account no.', 'account #'):
        return 'account'
    if text.lower() in _BILINGUAL:
        return _BILINGUAL[text.lower()]
    name = grid._NAME(text)
    if name in remittance.RECEIPT_REFERENCE_VARIANTS:
        return 'receipt'
    if remittance.supports_payment_label(text, signed=True):
        return 'paid'
    return _FIELD.get(name) or grid._field(text)


def receipt_id(text):
    # Accept a simple numbered reference, never a narrative or status suffix.
    return (re.fullmatch(r'(?:[A-Za-z]{1,8}[-_.]?[A-Za-z]?)?[0-9]{1,32}',text)
            and map_terms.identifier('receipt',text)
            and not map_terms.qualified(text) and not _RESTRICTION.search(charges.key(text))
            and not re.match(r'(?:nsf|stop|fail|reject|return|bounc|revok|invalid|refund|cancel|fake|void|test|expired|reverse|bad|error|denied|unpaid)',text,re.I))


def caption(text):
    return (_LABEL.fullmatch(text) and not _QUALIFIER.search(charges.key(text))
            and map_terms._caption_safe(text) and not _RESTRICTION.search(charges.key(text))
            and not re.search(r'\b(?:no|not|for|in|on|before|after|over|under|minor|major|net|'
                              r'payment|from|by|off|if|only|or|never|missing|late|owed|round|'
                              r'outstanding|today|waived|hold|terms|minimum|maximum|total|'
                              r'paid|to|due|millions?|thousands?|hundreds?)\b', text,re.I))


def notice(text):
    """Resolve only complete statements. A denial cannot cancel a later clause."""
    value = ' '.join(text.casefold().split()).rstrip('.')
    # Require an entire closed-state clause. Dates, conditions, exceptions,
    # a second clause or any amount leave the notice for investigation.
    subject = r'(?:(?:this|the) )?(?:bill|invoice|statement|charges?|items?|lines?)'
    dispute = rf'(?:(?:the|a|previous|former|billing|prior|original) )?disputes?(?: (?:on|over|about|for) {subject})?'
    closed = r'(?:closed|withdrawn|settled|dismissed|resolved)'
    if re.fullmatch(rf'(?:the )?(?:customer|client|buyer) (?:has not disputed (?:any |these |the )?'
                    rf'(?:items?|charges?|invoices?)|(?:has )?(?:withdrawn|withdrew|closed|resolved) {dispute})',value):
        return 'context'
    if re.fullmatch(rf'(?:billing |invoice )?dispute(?: status)? *[:=-] *(?:none|no|{closed})',value):
        return 'context'
    if re.fullmatch(rf'(?:no (?:active |open |current |outstanding )?{dispute}|'
                    rf'{dispute}(?: (?:was|were|is|are|has been|have been))? {closed}(?: and {closed})?(?: in full)?)',value):
        return 'context'
    if re.fullmatch(r'no (?:items?|charges?|services?|lines?)(?: (?:on|in) (?:this|the) '
                    r'(?:invoice|bill|statement))? (?:is|are) (?:in dispute|contested|disputed)|'
                    r'(?:this|the) (?:invoice|bill) is not (?:in dispute|disputed|contested)|'
                    r'no (?:active |open |current )?disputes?', value):
        return 'context'
    if re.fullmatch(rf'(?:an? |the )?(?:open|active|pending|unresolved) {dispute}|'
                    rf'(?:these|the) (?:items|charges|lines) (?:are|remain) in dispute|'
                    rf'(?:invoice |billing )?dispute (?:pending|under) review|'
                    rf'customer disputes (?:the )?charges on {subject}',value):
        return 'dispute'
    return grid._status(text,False)


def warning(text):
    value = text.casefold().strip(' .')
    if not re.search(r'\b(?:disputed|disputes?|contests?|contested|under protest)\b',value):
        return False
    if field(text)=='status' and grid._status(text,False)!='dispute':
        return False
    if re.fullmatch(r'dispute policy(?:: contact (?:accounts|billing) within '
                    r'[1-9][0-9]? days of issue)?|how to dispute',value):
        return False
    return notice(text)!='context'


def alert(pages):
    """Keyword sightings merit review. Only affirmative evidence reports a dispute."""
    uncertain = False
    for page in pages:
        for row in page:
            for cell in row.values():
                text=cell.text
                if not warning(text):
                    continue
                uncertain=True
                if notice(text)=='dispute':
                    return True,False
                for sentence in re.split(r'[.;!\n]+\s*|(?<=resolved) +(?=new dispute\b)|'
                                         r'(?<=withdrawn) +(?=new dispute\b)',text,flags=re.I):
                    phrase=' '.join(sentence.casefold().split()).strip(' .')
                    if notice(phrase)=='dispute' or re.fullmatch(
                            r'(?:(?:active|open) dispute: )?(?:the )?(?:customer|client|buyer|we) (?:currently )?(?:disputes?|contests?) '
                            r'(?:the |these |this )?(?:charges?|items?|amount|invoice|bill)(?: on invoice [a-z0-9._-]+)?|'
                            r'(?:new |open |active )?dispute(?: status)? *[:=-]? *(?:yes|active|open|pending)|'
                            r'(?:an? )?(?:open|active) dispute (?:covers|affects) (?:these|the) charges|'
                            r'invoice [a-z0-9._-]+ is disputed(?: in writing)?',phrase):
                        return True,False
    return False,uncertain


def _dispute(text, invoice):
    # A reference in a narrative must agree, character for character.
    ref = re.escape(invoice)
    return re.fullmatch(
        rf'(?:[Oo]pen dispute: )?(?:[Cc]ustomer (?:currently )?contests charges on invoice {ref}|'
        rf'[Ii]nvoice {ref} is disputed(?: in writing)?|[Tt]his invoice is disputed)'
        r'(?:\. (?:Payment on hold|This dispute remains open))?\.?', text)


class Statement:
    field = staticmethod(field)
    scoped_dispute = staticmethod(_dispute)
    inline_receipt = re.compile(r'(?i:receipt) ((?:R|RC|RCPT|REF|PAY)-[A-Z0-9]{4,16}) '
                                r'(?i:for invoice) ([A-Za-z0-9._-]+)')

    @staticmethod
    def heading(row):
        return teach_columns.heading({column: cell.text for column, cell in row.items()})

    def __init__(self,pages):
        self.pages = pages
        self.cells = {c.source:c for page in pages for row in page for c in row.values()}
        require(len(self.cells)==sum(len(row) for page in pages for row in page),_STOP)
        self.covered = {}
        self.rows = []
        self.lessons = []
        self.scope = {}
        self.schedules = []
        self.reference = None
        self.reference_requires_remittance = False
        self.payments = []
        self.credits = []
        self.sections = []
        self.status = []
        self.active = None
        self.register = None
        self.service_title = False
        self.expect = None
        self.title = None
        self.tab = 0
        self.receipt_ids = set()
        self.lots = {}
        self.history = []
        self.service_dates = set()
        self.signed_payment = False

    def mark(self,c,role):
        require(c.source not in self.covered,_STOP)
        self.covered[c.source] = role

    def emit(self,c,role,label='',ref=''):
        if role in grid._CONTROL | {'qty','rate','receipt','list_price','item','section_total'}:
            require(re.search('[0-9]',c.text),_STOP)
        self.mark(c,role)
        self.rows.append([role,c.source,c.text,label,ref])

    def ask(self,role,c,title,detail,action,**extras):
        self.lessons.append(dict(role=role,label=c.text,source=c.source,title=title,
                                 detail=detail,action=action,**extras))

    def identity(self,role,c,label,repeat=False):
        if role=='currency':
            require(c.text in charges.SUPPORTED,_STOP)
        elif role=='date':
            require(date.fromisoformat(c.text).isoformat()==c.text,_STOP)
        elif role=='period':
            normalize._period({'period':normalize.Cell(c.text,c.source,'period')})
        else:
            require(map_terms.identifier(role,c.text) and not _RESTRICTION.search(charges.key(c.text))
                    and not map_terms.qualified(c.text),_STOP)
        if role in self.scope:
            require(repeat and self.scope[role]==c.text,_STOP)
            return self.emit(c,'context',label)
        self.scope[role]=c.text
        self.emit(c,'context' if role in ('bill_to','date','reference') else role,label)

    def finish_section(self):
        if self.active:
            require(self.active['records'] and not self.active.get('repeat'),_STOP)
        self.active = None
        if self.register is not None:
            require(self.register[1],_STOP)
            self.register = None

    def pair(self,k,v,role):
        self.mark(k,'header')
        if role=='section_total':
            require(self.active and self.active['records'],_STOP)
            self.sections.append((v.source,self.active['items']))
        self.finish_section()
        if role in grid._SCOPE or role in ('date','reference'):
            if role=='reference':
                require(re.fullmatch(r'[A-Za-z]{1,8}[-_]?[0-9]{1,20}',v.text),_STOP)
                require('reference' not in self.scope,_STOP)
                self.scope['reference']=v.text
                return self.emit(v,'context',k.text)
            return self.identity(role,v,k.text)
        if role=='receipt':
            return self.payment_reference(k.text,v)
        if role in ('note','status'):
            return self.note(v,k.text,role=='status')
        if role=='credit':
            self.credits.append((k,v))
        if role=='paid':
            self.payments.append((k,v))
        require(role in grid._CONTROL or role=='section_total',_STOP)
        self.emit(v,role,k.text)

    def payment_reference(self, heading, cell, *, inline=False):
        require(self.reference is None and receipt_id(cell.text),
                f'{cell.source}. Ask for one exact receipt reference for this payment.')
        self.reference = cell
        self.reference_requires_remittance = inline or grid._NAME(heading) in remittance.RECEIPT_REFERENCE_VARIANTS
        return self.emit(cell,'context',heading)

    def note(self,c,label='',flag=False):
        if not flag and c.text.casefold().strip(' .') in ('thank you','thank you for your business'):
            return self.emit(c,'context',label)
        if flag:
            require(' '.join(c.text.casefold().split()).rstrip('.') not in {'unknown', 'not disclosed'},_STOP)
        role=grid._status(c.text,True) if flag else notice(c.text)
        if role=='unknown':
            self.status.append(c)
            role='dispute'
        self.emit(c,role,label)

    def begin(self,row,fields):
        header=tuple((j,c.text) for j,c in row.items())
        if self.active and self.active['header']==header:
            require(self.active['records'] and not self.active.get('repeat'),_STOP)
            self.active['repeat']=True
            for c in row.values():
                self.emit(c,'context','Repeated heading')
            return
        self.finish_section()
        require(len(self.schedules)<6,_STOP)
        c=row[fields['amount']]
        for j,cell in row.items():
            self.emit(cell,'header' if j==fields['amount'] else 'context','Service schedule')
        self.service_title=False
        self.active=dict(horizontal=isinstance(row,teach_source.Horizontal),header=header,fields=fields,records=[],locations=[],items=[],names=[],sheet=self.tab)
        self.schedules.append(self.active)
        self.ask('amount',c,'Which column shows each line’s cost?',
                 'Choose the full charge per service. Every row in this section will count.',
                 'Use this column', columns=[v.text for v in row.values()],slot=list(row).index(fields['amount']),
                 records=self.active['records'],locations=self.active['locations'])

    def service(self,row):
        t=self.active
        fields=t['fields']
        require(t['horizontal']==isinstance(row,teach_source.Horizontal),_STOP)
        require(row.keys()==set(fields.values()),_STOP)
        values={role:row[j] for role,j in fields.items()}
        name=values['service'].text
        require(not field(name) or field(name)=='service',_STOP)
        require(not re.search(r'\b(?:unpaid|gratis|waived|complimentary|canceled|optional|pending|'
                              r'unbilled|nonbillable|excluded|declined|unbillable|disputed|free)\b',name,re.I),_STOP)
        require(not _RESTRICTION.search(charges.key(name)),_STOP)
        self.mark(values['service'],'description')
        for role,c in values.items():
            if role in ('service','qty','rate','amount'):
                continue
            if role in ('invoice','currency'):
                self.identity(role,c,role,True)
            elif role=='work_date':
                require(date.fromisoformat(c.text).isoformat()==c.text,_STOP)
                self.service_dates.add(c.text)
                self.emit(c,'context','Service date')
            elif role=='period':
                self.identity(role,c,role,True)
            elif role=='status':
                self.note(c,'Dispute status',True)
            elif role=='list_price':
                self.emit(c,'list_price','List price only')
            else:
                if role=='unit':
                    unit=c.text.lower().removesuffix('s')
                    require(unit in ('each','hour','day','week','month','seat','unit','job','request','token'),_STOP)
                    headers=dict(t['header'])
                    for key in ('qty','rate'):
                        basis=teach_columns.duration(headers[fields[key]])
                        require(not basis or unit==basis,_STOP)
                elif role=='sku':
                    require(map_terms.sku(c.text),_STOP)
                elif role=='allocation':
                    require(re.fullmatch(r'[A-Za-z]+(?:[ -][A-Za-z]+){0,4}',c.text)
                            and map_terms._caption_safe(c.text) and not _RESTRICTION.search(charges.key(c.text))
                            and not _QUALIFIER.search(charges.key(c.text))
                            and not re.search(r'\b(?:closed|yes|no|open|settled|thank|unpaid|paid)\b',c.text,re.I),_STOP)
                else:
                    require(not _RESTRICTION.search(charges.key(c.text)) and not map_terms.qualified(c.text),_STOP)
                    require(role=='line_id' and (map_terms.identifier(role,c.text)
                            or re.fullmatch(r'0|[1-9][0-9]{0,30}',c.text)),_STOP)
                self.mark(c,role)
        if 'qty' in fields:
            self.emit(values['qty'],'qty','Quantity')
            self.emit(values['rate'],'rate','Unit price')
        self.emit(values['amount'],'item',name,values['line_id'].text if 'line_id' in values else '')
        t['names'].append(name)
        t['items'].append(values['amount'].source)
        t['records'].append([c.text for c in row.values()])
        t['locations'].append([c.source for c in row.values()])
        t['repeat']=False

    def consume(self,row):
        first,*rest=row.values()
        label=first.text
        names={j:c.text for j,c in row.items()}
        role=self.field(label)
        if len(rest) == 1 and invoice_status(label, rest[0].text) == 'final':
            require(not self.active and not self.expect and not self.service_title,
                    f'{first.source}. Place the invoice status outside the itemized charges.')
            self.mark(first, 'header')
            return self.emit(rest[0], 'context', 'Invoice status')
        if len(rest)==1 and not role:
            issue = remittance.invoice_posting_issue(label, rest[0].text)
            require(not issue, f'{rest[0].source}. {issue}')
        if self.service_title:
            fields=self.heading(row)
            require(fields,_STOP)
            return self.begin(row,fields)
        if self.register is not None and set(row)==set(self.register[0].values()):
            fields,entries=self.register
            if receipt_id(row[fields['receipt']].text):
                ident=row[fields['receipt']]
                target=row[fields['invoice']]
                require(map_terms.identifier('invoice',target.text) and ident.text.casefold() not in entries,_STOP)
                key=charges.key(ident.text)
                require(not _RESTRICTION.search(key) and not _RESTRICTION.search(charges.key(target.text)),_STOP)
                require(key not in self.receipt_ids and not map_terms.qualified(ident.text)
                        and not map_terms.qualified(target.text),_STOP)
                self.receipt_ids.add(key)
                entries.add(ident.text.casefold())
                for name,j in fields.items():
                    if name=='currency':
                        self.identity('currency',row[j],'Currency',True)
                    elif name!='amount':
                        self.mark(row[j],'reference')
                self.emit(row[fields['amount']],'receipt',f'Invoice {target.text} · Receipt {ident.text}',target.text)
                return
        if len(rest)==1 and (pair:=self.inline_receipt.fullmatch(label)):
            ident,target=pair.groups()
            key=charges.key(ident)
            require(re.search(r'[0-9]',ident) and not re.search('[A-Z]{3}',ident.split('-')[1])
                    and map_terms.identifier('receipt',ident) and map_terms.identifier('invoice',target)
                    and key not in self.receipt_ids and not _RESTRICTION.search(key)
                    and not map_terms.qualified(ident) and not map_terms.qualified(target)
                    and not _RESTRICTION.search(charges.key(target))
                    and not re.search('nsf|stop|chargedback|bounc|revok|refund|unsuccessful',key),_STOP)
            self.finish_section()
            self.receipt_ids.add(key)
            self.mark(first,'reference')
            self.emit(rest[0],'receipt',f'Invoice {target} · Receipt {ident}',target)
            return
        header=grid._heading(names)
        if self.expect:
            kind='receipt' if header and header[0]=='receipt' else role
            require(kind in self.expect and len(rest)>0,_STOP)
            self.expect=None
        if header and header[0]=='receipt':
            self.finish_section()
            require({'invoice','receipt','amount'}<=header[1].keys()<=
                    {'invoice','receipt','amount','currency'},_STOP)
            self.register=header[1],set()
            for c in row.values():
                self.emit(c,'context','Receipt register')
            return
        if fields := self.heading(row):
            return self.begin(row,fields)
        if len(rest)==1 and role in (grid._SINGLE | {'receipt','reference','section_total'}):
            require(not self.active or role not in grid._SCOPE,_STOP)
            if role=='status' and grid._NAME(label) in ('status','billingstatus'):
                require(grid._status(rest[0].text,False)=='dispute',_STOP)
            if self.active and role in grid._CONTROL and 'qty' in self.active['fields']:
                # A control printed under a unit rate cannot become a line amount.
                index=list(row)[1]
                if not self.active['horizontal'] and index in (self.active['fields']['qty'],self.active['fields']['rate']):
                    require(self.active['records'] and self._detached(first),_STOP)
            return self.pair(first,rest[0],role)
        tab_title = bool(re.fullmatch(r'Sheet [0-9]+',first.source))
        if not rest and (grid._NAME(label) in grid._TITLES or _SECTION.fullmatch(label)
                         or tab_title and
                         re.fullmatch(r'(?:sheet ?[0-9]+|cover|detail|line detail|billing|ledger|service lines|'
                                      r'items|summary|remittance|charges|work|account|bill|invoice records)',label,re.I)):
            self.finish_section()
            name=charges.key(label)
            if name.startswith(('payment','receipt','remittanc')) and not (tab_title and name=='remittance'):
                self.expect={'receipt','paid','invoice_paid'}
            elif name.startswith('credit'):
                self.expect={'credit'}
            elif name.startswith('tax'):
                self.expect={'tax'}
            self.mark(first,'section')
            return
        if not rest and re.fullmatch(r'dispute policy: contact (?:accounts|billing) within '
                                     r'[1-9][0-9]? days of issue\.?',label,re.I):
            return self.emit(first,'context','Dispute instructions')
        if not rest and (warning(label) or notice(label)!='unknown'):
            return self.note(first)
        if not rest and (match:=re.fullmatch(r'([A-Za-z .#_-]{2,40}): *([A-Za-z0-9_.-]{1,96})',label)):
            kind=field(match[1])
            if kind in ('invoice','currency','account','date','period'):
                self.finish_section()
                return self.identity(kind,teach_source.Cell(match[2],first.source),match[1])
            if kind=='receipt':
                return self.payment_reference(match[1],teach_source.Cell(match[2],first.source),inline=True)
        if (not first.source.startswith('Sheet ') or ' · ' in first.source) and (not self.title and not self.active and 'invoice' not in self.scope and
                (not rest or len(rest)==1 and rest[0].text.lower() in ('invoice','tax invoice','bill')) and
                caption(label)):
            self.title=first
            self.emit(first,'context','Opening title')
            if rest:
                self.emit(rest[0],'context','Document type')
            self.ask('title',first,'Is this the supplier’s name?',
                     'Confirm only if this is a name. Stop if it describes a price, scale or payment condition.',
                     'Yes, supplier name')
            return
        # Only a nonfinancial section name directly above a complete service
        # schedule can be confirmed. Never skip arbitrary orphaned text.
        if (not rest and 'invoice' in self.scope and not self.expect and
                not re.fullmatch(r'Sheet [0-9]+',first.source) and
                re.fullmatch(rf'(?:{teach_columns._DOMAIN}|cloud|software|network|data|technical|model|'
                             r'compute|inference|professional|training|instrument|contractor|field|office|'
                             r'transcription|database|api|media|platform|hardware|subscription) '
                             r'(?:work|services|support|visits|rentals|'
                             r'operations|usage|sessions|maintenance|activity|deliveries|production|'
                             r'items|equipment|repairs)(?: [-/] (?:east|west|north|south))?',label,re.I)
                and not _QUALIFIER.search(charges.key(label)) and not _RESTRICTION.search(charges.key(label))
                and map_terms._caption_safe(label)):
            self.finish_section()
            self.service_title=True
            self.mark(first,'section')
            self.ask('title',first,'Does this section list services on this bill?',
                     'Confirm only if the next table contains current service charges.',
                     'Yes, current services',section=True)
            return
        require(self.active is not None,_STOP)
        self.service(row)

    def _detached(self,first):
        """A separate summary must start after a physical break, not in a priced row."""
        def line(loc):
            digits=re.findall(r'[0-9]+',loc)
            return int(digits[0] if loc.startswith('Line') else digits[-1])
        return line(first.source)>line(self.active['items'][-1])+1

    def closed_history(self,part):
        """Only a separately labelled, excluded, fully closed block can be historical."""
        if not part or len(part[0])!=1 or next(iter(part[0].values())).text.lower() not in (
                'prior history','account history','closed periods','previous periods'):
            return part
        require(len(part)>=4 and len(part[1])==1 and not self.history,_STOP)
        text=next(iter(part[1].values()))
        require(re.fullmatch(r'(?:prior|previous|past) periods(?: only)? [-–] closed, excluded from '
                             r'(?:this|current) (?:invoice|bill)\.?',text.text,re.I),_STOP)
        require([c.text.lower() for c in part[2].values()]==['period','amount','outstanding'],_STOP)
        for row in part[:3]:
            for cell in row.values():
                self.emit(cell,'context','History heading')
        end=3
        for row in part[3:]:
            if row.keys()!=part[2].keys():
                break
            period,amount,balance=row.values()
            match=re.fullmatch(r'([12][0-9]{3})(?: Q([1-4])|-(0[1-9]|1[0-2]))',period.text)
            require(match and re.fullmatch(r'(?:[0-9]+(?:[.,][0-9]{1,2})?|[0-9]{1,3}(?:,[0-9]{3})+\.[0-9]{2}|[0-9]{1,3}(?:\.[0-9]{3})+,[0-9]{2})',amount.text) and
                    re.fullmatch(r'0(?:[.,]00?)?',balance.text),_STOP)
            month=(int(match[1]),3*int(match[2]) if match[2] else int(match[3]))
            require(not self.history or self.history[-1]<month,_STOP)
            self.history.append(month)
            for cell in row.values():
                self.emit(cell,'context','Closed history')
            end+=1
        require(self.history,_STOP)
        self.ask('history',text,'Are these earlier periods closed?',
                 'Each shows nothing outstanding. Confirm they’re separate from this bill.',
                 'Yes, keep separate')
        return part[end:]

    def defer_unreferenced_payment(self, heading, value):
        return False

    def has_schedule_scope(self, schedule):
        return 'invoice' in schedule['fields']

    def reference_receipts_compatible(self):
        return False

    def build(self):
        for tab,page in enumerate(self.pages):
            self.tab=tab
            for side,part in enumerate(teach_source.sections(page)):
                if side and part:
                    for cell in part[0].values():
                        self.emit(cell,'context','Summary heading')
                    part=part[1:]
                    require(part and all(len(r)==2 and self.field(next(iter(r.values())).text) in
                            grid._CONTROL | {'status','receipt'} for r in part),_STOP)
                for row in teach_source.orient(self.closed_history(part)):
                    tables.checkpoint()
                    self.consume(row)
                self.finish_section()
                require(not self.expect and not self.service_title,_STOP)
        require(self.schedules and self.covered.keys()==self.cells.keys(),_STOP)
        require(len(self.rows)<=600 and {'currency','invoice'}<=self.scope.keys(),_STOP)
        ids=[r[0] for r in self.rows]
        require(ids.count('total')==1 and ids.count('due')+ids.count('closing')==1,_STOP)
        period=self.scope.get('period','')
        if period and self.service_dates:
            bounds=normalize._period({'period':normalize.Cell(period,'','period')}).split(' to ')
            for day in self.service_dates:
                require(day[:7]==period if len(bounds)==1 else bounds[0]<=day<=bounds[1],_STOP)
        if self.history:
            start=period or self.scope.get('date')
            require(start and 'opening' not in ids,_STOP)
            for day in self.service_dates | {start}:
                require(self.history[-1]<tuple(map(int,day[:7].split('-'))),_STOP)
        require(all(ids.count(k)<=1 for k in grid._CONTROL),_STOP)
        require(all(self.scoped_dispute(c.text,self.scope['invoice']) for c in self.status),_STOP)
        self.validate_descriptions()
        line_ids=[charges.key(r[4]) for r in self.rows if r[0]=='item' and r[4]]
        require(len(line_ids)==len(set(line_ids)),_STOP)
        descriptions=[charges.key(r[3]) for r in self.rows if r[0]=='item']
        require(len(set(descriptions))==len(descriptions) or len(line_ids)==len(descriptions),_STOP)
        number=self.scope['invoice']
        references=[r[4] for r in self.rows if r[0]=='receipt']
        require(references.count(number)<=1 and all(
            ref==number or charges.key(ref)!=charges.key(number) for ref in references),_STOP)
        # Different sheets can only be joined when their common invoice scope is explicit.
        for t in self.schedules:
            if len({s['sheet'] for s in self.schedules})>1:
                require(self.has_schedule_scope(t),_STOP)
        for k,v in self.credits:
            if charges.key(k.text) in ('abonocredit','credit','credits','accountcredit','servicecredit') and re.search('[1-9]',v.text) and not v.text.startswith(('-','(')):
                self.ask('credit',k,'Does this credit reduce the bill?',
                         'Confirm only if the issuer identifies this as a deduction. We’ll check the printed total.',
                         'Yes, deduct it',value=v.text)
        if self.reference:
            require('opening' not in ids and len(self.payments)==1 and
                    ('receipt' not in ids or self.reference_receipts_compatible()),_STOP)
        for k,v in self.payments:
            if 'opening' not in ids and 'receipt' not in ids:
                require('invoice_paid' not in ids,_STOP)
                if re.search('[1-9]',v.text):
                    if not self.reference and self.defer_unreferenced_payment(k,v):
                        continue
                    require(self.reference,_STOP)
                    self.signed_payment=v.text.startswith(('-', '('))
                    requires_remittance = False
                    if self.signed_payment:
                        from .mapping import _printed_money
                        token = _printed_money(v.text, self.scope['currency'])
                        require(remittance.supports_payment_label(k.text,signed=True) and
                                re.fullmatch(r'-[0-9][0-9,.]*', token),
                                f'{v.source}. Ask the issuer whether this payment is a deduction and how its sign is printed.')
                        requires_remittance = (charges.key(k.text) != 'paymentreceived' or
                                               self.reference_requires_remittance)
                    self.ask('payment',k,'Does this payment apply to this invoice?',
                             f'Confirm receipt {self.reference.text} against invoice {self.scope["invoice"]} using your remittance record.',
                             'Yes, deduct this receipt' if self.signed_payment else 'Yes, this invoice',value=v.text,
                             deduction=self.signed_payment,requiresRemittance=requires_remittance)
        require(len(self.lessons)<=10,_STOP)
        slots=[l for l in self.lessons if l['role']=='amount']
        if len(slots)==1:
            # Role layout only. Never hash user titles, identifiers or amounts for reuse.
            shape=[self.schedules[0]['horizontal'],sorted(self.schedules[0]['fields'].items()),list(dict.fromkeys(ids)),len(self.pages),
                   [q['role'] for q in self.lessons],len(references),len(self.sections),self.signed_payment,
                   self.scope['currency'], [len(p)>0 for p in self.pages],
                   [self.covered[c.source] for p in self.pages for row in p for c in row.values()
                    if self.covered[c.source] in ('section','header','reference')]]
            slots[0]['shape']=sha256(repr(shape).encode()).hexdigest()
        return self

    def service_description(self, source, name):
        return name

    def validate_descriptions(self):
        # A trailing lot or batch number is a reference only when the same
        # service is independently printed in this schedule. Never strip prose.
        for schedule in self.schedules:
            names=set(schedule['names'])
            for source,name in zip(schedule['items'],schedule['names']):
                match=re.fullmatch(r'(.+), +(lot|batch|visit) +([1-9][0-9]{0,5})',name,re.I)
                if match and match[1] in names:
                    name=self.lots[source]=match[1]
                require(grid._service(self.service_description(source, name), self.scope['currency']),
                        f'{source}. Ask the issuer if this line is a current service, a payment or an adjustment.')
    def coverage(self):
        return [dict(role=self.covered[key],source=key,value=c.text) for key,c in self.cells.items()]

    def prepare(self,rows,amounts):
        """Resolve confirmed roles only on the settlement copy, preserving the original transcript."""
        values={r[1]:amounts[i] for i,r in enumerate(rows) if i in amounts}
        for key,items in self.sections:
            require(sum(values[s] for s in items)==values[key],f'{key}. This section subtotal does not add up.')
        for i,(role,loc,raw,label,ref) in enumerate(rows):
            if loc in self.lots:
                rows[i]=[role,loc,raw,self.lots[loc],ref]
            if role=='list_price':
                require(amounts[i]>=0,_STOP)
            if role in ('section_total','list_price'):
                rows[i]=['context',loc,raw,label,ref]
            if role=='credit' and any(q['role']=='credit' for q in self.lessons):
                require(amounts[i]>0,_STOP)
                rows[i]=[role,loc,raw,'Credit applied',ref]
            if role=='paid' and not any(r[0] in ('opening','receipt') for r in rows):
                if self.signed_payment:
                    # Only an explicitly confirmed signed receipt can be
                    # normalized. Preserve numeric XLSX types and original rows.
                    require(amounts[i]<0,_STOP)
                    raw=type(raw)(raw[1:])
                    amounts[i]=-amounts[i]
                require(amounts[i]>=0 and (not amounts[i] or self.reference),_STOP)
                rows[i]=['invoice_paid',loc,raw,label,ref]
