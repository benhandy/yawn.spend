"""Short-lived source selections. Reparse the complete attachment on every move."""
from hashlib import sha256
import csv
import json
import re

from . import map_grid, map_text, remittance, settlement, tables
from .charges import Invalid, SUPPORTED
from .ingest import check, display
from .map_check import verify

MONEY = {'rate','item','total','subtotal','tax','credit','discount','opening','invoice_paid','paid','due','closing','receipt'}
MONEY.update({'section_total','list_price','witness'})
VERSION = b'yawn.mapping.5\0'


def _source(raw):
    if raw.lstrip().startswith(b'%PDF'):
        return []
    rows = map_grid.parse(raw)
    if not rows and not raw.lstrip().startswith((b'PK', b'[', b'{')):
        rows = map_text.parse(raw)
    if not rows or len(rows) > 600 or sum(len(s) for row in rows for s in row) > 180_000:
        return []
    if any(tables.CONTROL.search(s) for row in rows for s in row):
        return []
    return rows


_LOCALIZED = re.compile(
    r'(?P<sign>-|\()?(?P<mark>[A-Z]{3} |(?:US|CA?|AU?|NZ|HK|SG)?\$|[£€¥])?'
    r' *(?P<inner>-)?(?P<amount>[0-9][0-9.,]*)(?P<end>\))?')
_DOLLARS = {'A$':'AUD','AU$':'AUD','C$':'CAD','CA$':'CAD','US$':'USD',
            'NZ$':'NZD','HK$':'HKD','SG$':'SGD'}


def _printed_money(token, code):
    """Strip a corroborating marker on a copy. Never discard a sign or scale."""
    from .text_review import _SYMBOLS
    if isinstance(token, tables.Numeric):
        return token
    value = _LOCALIZED.fullmatch(token)
    if not value or not (value['mark'] or value['sign']=='('):
        return token
    if value['inner'] and (value['sign'] or not value['mark']):
        raise Invalid('Check the sign on this amount.')
    if bool(value['end']) != (value['sign']=='('):
        raise Invalid('Check the sign and parentheses on this amount.')
    mark = value['mark']
    if mark and code not in _SYMBOLS.get(mark, {_DOLLARS.get(mark, mark.strip())}):
        raise Invalid('This currency symbol conflicts with the bill. Request a single currency.')
    return ('-' if value['sign'] or value['inner'] else '') + value['amount']


def _styles(rows, code):
    """Syntax only. No equations, rounding or totals may break a decimal tie."""
    invoice = next(r[2] for r in rows if r[0]=='invoice')
    # A payment for a different invoice cannot establish this bill's scale.
    # Its number still has to be well-formed, but is never used or converted.
    local = {}
    for i,(role,_,value,_,ref) in enumerate(rows):
        if role=='separate' or (role=='receipt' and ref!=invoice):
            for style in ('dot','comma'):
                try:
                    if settlement._denominated(value,code,style)>0:
                        break
                except Invalid:
                    continue
            else:
                return {}
        elif role in MONEY or role=='qty':
            local[i]=value
    reads = {}
    for style in ('dot', 'comma'):
        try:
            reads[style] = {i:settlement._denominated(value, code, style)
                            for i,value in local.items()}
        except Invalid:
            continue
    if len(reads) == 2 and reads['dot'] == reads['comma']:
        del reads['comma']
    return reads


def _bind(raw, rows, path):
    # Each decision names an index into this ordered source transcript. Include
    # coordinates and inferred roles so a revised reader invalidates old answers.
    data = json.dumps([rows,path],ensure_ascii=True,separators=(',',':')).encode()
    return sha256(VERSION + sha256(raw).digest() + data).hexdigest()


def _match_choice(request):
    match = request.get('match')
    check('match' not in request or (
        type(match) is str and re.fullmatch(r'[a-f0-9]{64}', match) and 'move' not in request))
    return match


def _payment_target(rows, payment, invoice, currency, style, receipt=None, applied=None):
    number, code, paid = rows[invoice], rows[currency], rows[payment]
    return remittance.PaymentTarget(invoice=number[2], invoice_source=number[1], currency=code[2],
                         currency_source=code[1], amount=paid[2] if applied is None else applied,
                         amount_source=paid[1], style=style,
                         receipt=receipt.text if receipt else '', receipt_source=receipt.source if receipt else '',
                         payment_label=paid[3])


def _normalize_signed_payment(model, rows, amounts, payment, currency):
    """Convert a corroborated deduction once while keeping the signed source row."""
    amounts[payment] = -amounts[payment]
    role, witness, _, heading, ref = rows[payment]
    rows[payment] = [role, witness, tables.Numeric(display(amounts[payment])), heading, ref]
    model['money'][payment] = settlement._show(amounts[payment], currency)
    model['paymentDeduction'] = True


def _attach_receipt(model, rows, amounts, payment, target, attachment, choice, binding):
    """Supply one verified witness to the existing allocator. Never replace a printed payment."""
    missing = 'Add a remittance that names this invoice and the amount applied to it.'
    evidence = dict(status='needed', detail=missing, invoice=target.view(), deduction=amounts[payment] < 0)
    evidence['invoice']['amount'] = model['rows'][payment][2]
    if attachment is None:
        model['remittance'] = evidence
        return missing
    try:
        evidence.update(remittance.detached(attachment).propose(target))
    except Invalid as exc:
        evidence.update(status='held', detail=str(exc))
    evidence['invoice']['amount'] = model['rows'][payment][2]
    model['remittance'] = evidence
    if evidence['status'] != 'match':
        return evidence['detail']
    candidate = evidence['candidate']
    normalized = candidate.pop('checkedAmount')
    token = sha256(b'yawn.remittance.1\0' + binding.encode() + sha256(attachment).digest()).hexdigest()
    if choice != token:
        evidence['token'] = token
        if choice is not None:
            evidence['detail'] = 'The evidence or invoice selections changed. Check the match again.'
        return evidence['detail']
    source = 'Remittance · ' + candidate['amountSource']
    location = len(rows)
    label = f"Invoice {target.invoice} · Receipt {candidate['receipt']}"
    if amounts[payment] < 0:
        _normalize_signed_payment(model, rows, amounts, payment, target.currency)
    rows.append(['receipt', source, normalized, label, target.invoice])
    model['rows'].append(['receipt', source, candidate['amount'], label])
    amounts[location] = settlement._denominated(normalized, target.currency, target.style)
    model['money'][location] = settlement._show(amounts[location], target.currency)
    model.update(receipt=location, match=token)
    evidence.update(status='confirmed', detail='The records identify one allocation to this invoice.')
    return None


def _step(model, raw, rows, path, move, disputed, plan=None, *,
          attachment=None, match=None, review_stamp=None):
    def ids(role):
        return [i for i,r in enumerate(rows) if r[0] == role]

    def stop(reason, index=None):
        model.update(stage='hold', reason=reason, focus=index)

    def take(stage, valid):
        model['stage'] = stage
        if not actions:
            return None
        action = actions.pop(0)
        check(type(action) is list and all(type(i) is int for i in action) and valid(action))
        return action

    updated = path + ([] if move is None else [move])
    binding = review_stamp or _bind(raw, rows, updated)
    actions = updated.copy()
    def process():
        group = None
        detached_reference = None
        workbook_scope = getattr(plan, 'workbook_scope', None)
        if plan:
            model.update(teaching=True, taught=[], coverage=plan.coverage())
            if workbook_scope:
                model['linkedSheets'] = workbook_scope.witnesses
            for lesson in plan.lessons:
                can_attach = lesson['role'] == 'payment' and plan.reference is not None
                required = bool(lesson.get('requiresRemittance') or workbook_scope and lesson.get('deduction'))
                answer = take('teach', lambda a: a == [1] or a == [0] and not required or can_attach and a == [2])
                if not answer:
                    model['lesson']=dict(lesson, requiresRemittance=required)
                    if can_attach:
                        target = _payment_target(rows, ids('paid')[0], ids('invoice')[0], ids('currency')[0],
                                                 'dot', plan.reference)
                        model['remittance'] = dict(status='needed', enter=True, invoice=target.view(),
                                                   required=required, deduction=bool(lesson.get('deduction')),
                                                   detail='Add a remittance that shows the printed receipt and the amount applied.')
                    return
                if answer == [2]:
                    # Keep the choice to require proof even if the separate
                    # attachment is later removed.
                    detached_reference = plan.reference
                    continue
                if answer==[1]:
                    model["unresolved"]=lesson
                    return stop('Ask the issuer to clarify this entry before including it. No figures were released.',
                                next((i for i,r in enumerate(rows) if r[1]==lesson['source']),None))
                model['taught'].append({k:lesson[k] for k in ('label','action','source','role')})
                if lesson.get('shape'):
                    model.update(slot=lesson['slot'],shape=lesson['shape'])
            group=[ids('item')[0],ids('item')[-1]]
        if 'tables' in model:
            pick = take('table', lambda a:len(a) in (1,3) and a[0]==0 and bool(model['tables'][0]['options']))
            if not pick:
                return
            table = model.pop('tables')[0]
            del model['context']
            model.update(tableLabel=table['title'],shape=table['shape'],slot=table['slot'])
            # The selected heading includes every repeated occurrence. Restricting
            # its bounds is a preview only until all source rows are covered.
            items = ids('item')
            if len(pick)==3:
                check(0<=pick[1]<=pick[2]<len(table['records']))
            if ids('unknown') or len(items)!=len(table['records']):
                return stop('This entry could change the bill. Ask for its purpose, amount and sign.',
                            next(iter(ids('unknown')),None))
            group = [items[0],items[-1]] if len(pick)==1 else [items[pick[1]],items[pick[2]]]
            for i in ids('caption'):
                rows[i] = ['context', *rows[i][1:]]
        items = ids('item')
        headers = ids('header')
        invoice = ids('invoice')
        if len(invoice) != 1 or len(ids('currency')) != 1:
            return stop('Get one invoice number and one currency for this statement.')
        number = rows[invoice[0]][2]
        code = rows[ids('currency')[0]][2]
        if code not in SUPPORTED:
            return stop('Request a supported three-letter billing currency.')
        model.update(currency=code, first=items[0], last=items[-1], focus=(headers or items)[0])
        unknown = ids('unknown')
        if unknown:
            return stop('This entry could change the bill. Request an itemized breakdown with its purpose and sign.',
                        unknown[0])
        if len(ids('total')) > 1:
            return stop('More than one invoice total. Ask for a single final statement.',ids('total')[1])
        # Keep printed tokens in the viewer. Strip a currency marker only on a
        # verified copy and only if the billing currency independently agrees.
        for i,(role,location,value,label,ref) in enumerate(rows):
            if role in MONEY:
                try:
                    token = _printed_money(value, code)
                    if role == 'receipt' and workbook_scope:
                        # Resolve the allocation without borrowing the charge sheet's locale.
                        values = set(remittance._detached_values(token, code).values())
                        if len(values) != 1:
                            return stop('The remittance number format is ambiguous. Ask for an ungrouped applied amount.', i)
                        applied = values.pop()
                        if applied <= 0:
                            return stop('Check the payment sign on the remittance sheet. Ask for a positive applied amount.', i)
                        token = tables.Numeric(display(applied))
                    rows[i] = [role,location,token,label,ref]
                except Invalid as exc:
                    return stop(str(exc),i)
        reads = _styles(rows, code)
        if not reads:
            return stop(settlement.FORMAT)
        if len(reads) == 2:
            source = next(i for i,v in reads['dot'].items() if reads['comma'][i] != v)
            if rows[source][0]=='qty':
                options = [display(values[source])+' units' for values in reads.values()]
            else:
                options = [settlement._show(values[source],code) for values in reads.values()]
            model.update(focus=source, decimal=source,
                         options=options)
            pick = take('decimal',lambda a:a in ([source,0],[source,1]))
            if not pick:
                return
            style = list(reads)[pick[1]]
            model.update(style=style,reading=options[pick[1]],focus=(headers or items)[0])
        else:
            style = next(iter(reads))
        amounts = reads[style]
        model['money'] = {i:settlement._show(n, code) for i,n in amounts.items() if rows[i][0]!='qty'}
        group = group or take('charges', lambda a:(len(a)==1 and a[0] in headers) or
                     (len(a)==2 and all(i in items for i in a) and a[0]<=a[1]))
        if not group:
            return
        subset = items if len(group)==1 else [i for i in items if group[0]<=i<=group[1]]
        model.update(selected=subset, sum=settlement._show(sum(amounts[i] for i in subset),code))
        if items != subset:
            missing = next(i for i in items if i not in subset)
            return stop('Another service is outside your selection. Include every charge before checking the total.',missing)
        receipts = ids('receipt')
        payments = ids('paid')
        if receipts:
            model['focus'] = receipts[0]
            if any(not rows[i][4] for i in receipts):
                return stop('A receipt lacks an invoice number. Ask for a remittance record showing where it was applied.',
                            next(i for i in receipts if not rows[i][4]))
            selected = take('receipt',lambda a: len(a)==1 and a[0] in receipts)
            if not selected:
                return
            model['receipt'] = model['focus'] = selected[0]
            if rows[selected[0]][4] != number:
                model['retryReceipt'] = True
                return stop('This receipt names another invoice. A matching amount cannot link it to this bill.',
                            selected[0])
            if workbook_scope:
                model['worksheetPayment'] = workbook_scope.applied_receipts[rows[selected[0]][1]]
            if workbook_scope and len(payments) == 1 and amounts[payments[0]] < 0:
                allocation = workbook_scope.applied_receipts.get(rows[selected[0]][1])
                if (not allocation or not remittance.supports_payment_label(rows[payments[0]][3], signed=True)
                        or ids('opening') or ids('invoice_paid')):
                    return stop('A signed deduction needs an explicitly allocated receipt for this invoice.', payments[0])
                if amounts[selected[0]] != -amounts[payments[0]]:
                    return stop('The printed payment and the amount applied on the remittance sheet differ.', selected[0])
                _normalize_signed_payment(model, rows, amounts, payments[0], code)
        eligible_payment = len(payments) == 1 and amounts[payments[0]] != 0 and remittance.supports_payment_label(
            rows[payments[0]][3], signed=amounts[payments[0]] < 0)
        external = (eligible_payment and not receipts and not ids('opening') and not ids('invoice_paid')
                    and len(ids('total')) == 1 and len(ids('due')) == 1
                    and (not plan or detached_reference or getattr(plan, 'pending_payment', None) == rows[payments[0]][1]))
        if external:
            sheet_rows = {r[1].split(' · ', 1)[0] for r in rows
                          if r[0] in MONEY | {'invoice', 'currency', 'qty'} and r[1].startswith('Sheet ')}
            if detached_reference and detached_reference.source.startswith('Sheet '):
                sheet_rows.add(detached_reference.source.split(' · ', 1)[0])
            if len(sheet_rows) > 1 and not workbook_scope:
                return stop('Get a single invoice sheet with its invoice number, currency, charges and payment shown together.',
                            payments[0])
            applied = tables.Numeric(display(amounts[payments[0]]))
            target = _payment_target(rows, payments[0], invoice[0], ids('currency')[0], style, detached_reference, applied)
            reason = _attach_receipt(model, rows, amounts, payments[0], target, attachment, match, binding)
            if reason:
                return stop(reason, payments[0])
        elif detached_reference is not None:
            return stop('Get one explicit applied payment with a final invoice total and amount due.')
        elif attachment is not None:
            return stop('Remove the separate remittance to continue with the payment evidence on this bill.')
        try:
            if plan:
                plan.prepare(rows,amounts)
            result = verify(rows, style, disputed, confirmed_scale=len(reads)==2,
                            service_description=plan.service_description if plan else None)
        except Invalid as exc:
            cause = exc.__cause__
            if plan and isinstance(cause, settlement.Mismatch) and cause.kind == 'product':
                model['equation'] = str(cause)
            return stop(str(exc))
        if external:
            result['evidence']['locations']['applied remittance'] = rows[model['receipt']][1]
            result['evidence']['confirmations'].append('Invoice allocation corroborated by a separate remittance')
            result['facts'][0] = 'Payment is not authorized. The check used the supplied documents.'
            result['facts'].append('The remittance corroborates the printed deduction. Cash clearance was not checked.')
        if plan:
            for n,q in enumerate(model['taught'],1):
                result['evidence']['confirmations'].append(q['role']+' interpretation')
                result['evidence']['locations'][f'choice {n}']=q['source']
            result['facts'].append('You identified the financial roles. Only the printed arithmetic was checked.')
            if workbook_scope:
                for sheet in workbook_scope.witnesses:
                    result['evidence']['locations'][sheet['source']+' invoice reference'] = sheet['invoiceSource']
                    result['evidence']['locations'][sheet['source']+' currency'] = sheet['currencySource']
                for source in plan.total_witnesses:
                    result['evidence']['locations'][source+' corroborating figure'] = source
                result['facts'].append('The worksheet references and currency agree. Repeated matching totals were checked once.')
            if any(q['role']=='payment' for q in model['taught']):
                result['facts'].append('You linked the payment. Confirm allocation against the remittance before paying.')
        if model.get('tableLabel'):
            if any(r[0]=='caption' for r in original):
                result['evidence']['confirmations'].append('unlabelled title')
                result['facts'].append('You treated the opening title as context. It does not identify the issuer.')
            result['evidence']['confirmations'].append('service amount column')
            result['evidence']['locations']['service column'] = model['tableLabel']
            result['facts'].append('You identified the service cost column. Only the printed arithmetic was checked.')
        check(result['trust']['checkedCharges'] and result['trust']['reviewable'])
        if result['trust']['checkedBalance']:
            due = amounts[(ids('due') or ids('closing'))[0]]
            payment = ids('paid') or ids('invoice_paid') or ([model['receipt']] if receipts else [])
            if payment:
                model['beforePayment'] = settlement._show(due + amounts[payment[0]],code)
            model['creditBalance'] = due < 0
        model.update(stage='checked', focus=(ids('due') or ids('closing') or ids('total') or items)[0])
        return result

    # Bind the transcript as printed, including all currency symbols.
    original = rows
    rows = list(rows)
    result = process()
    check(not actions)
    model.update(path=updated,stamp=binding)
    return result


def _progressive(view, raw, request, review, disputed, uncertain_notice, attachment=None):
    from .progressive import FIRST_QUESTION, MAX_MOVES

    anchors = [[q['role'], q['source']] for q in review.questions.values()]

    def stamp(path):
        return _bind(raw, anchors, path)

    if request is None:
        view['inspectOffer'] = dict(stamp=stamp([]), disputed=disputed, table=True,
                                    count=len(review.sections), held=False, progressive=True)
        if uncertain_notice and not disputed:
            view['inspectOffer']['checkNotice'] = True
        return view

    check(type(request) is dict and request.keys() <= {'path', 'stamp', 'move', 'match'})
    match = _match_choice(request)
    path = request.get('path')
    check(type(path) is list and len(path) <= MAX_MOVES and request.get('stamp') == stamp(path))
    move = request.get('move')
    check('move' not in request or type(move) is list and 1 <= len(move) <= 3
          and all(type(value) is int for value in move))
    if move is not None:
        check(len(path) < MAX_MOVES, 'Reopen the file to begin a new set of selections.')
    decisions = {}
    financial_moves = []
    editing = move is not None and len(move) == 2 and move[0] == -1
    updated = path if move is None or editing else path + [move]
    for entry in updated:
        check(type(entry) is list and 1 <= len(entry) <= 3 and all(type(value) is int for value in entry))
        if entry[0] >= FIRST_QUESTION:
            review.apply(decisions, entry)
            financial_moves.clear()
        else:
            check(all(number in decisions for number in review.questions) and len(financial_moves) < 12)
            financial_moves.append(entry)

    next_question = review.available(decisions)
    model = dict(progressive=True, disputed=disputed, rows=[], stage='progress',
                 path=updated, stamp=stamp(updated), taught=review.history(decisions),
                 coverage=review.coverage(decisions))
    if uncertain_notice and not disputed:
        model['checkNotice'] = True
    if review.scope_error:
        check(not path and move is None)
        model.update(stage='hold', reason=review.scope_error)
    elif editing:
        check(move[1] in decisions)
        model.update(question=review.questions[move[1]], editing=True)
    elif next_question is not None:
        model['question'] = review.questions[next_question]
    elif len(decisions) != len(review.questions) or any(option < 0 for option in decisions.values()):
        deferred = next((q for number, q in review.questions.items()
                         if q.get('recovery') and decisions.get(number) == -1), None)
        if deferred:
            model.update(stage='hold', rows=[['unknown', deferred['source'], deferred['label'], 'Unresolved source']],
                         focus=0, reason='Ask the issuer what this entry means and how its sign affects this invoice.')
        elif any(q['role'] == 'sheet_scope' and decisions.get(n) == -1 for n,q in review.questions.items()):
            model.update(stage='hold', reason='Confirm which worksheets belong to this invoice before checking a balance.')
        else:
            model.update(stage='hold', reason='Some sections still need an answer. Reopen an answer or ask the issuer to clarify.')
    else:
        plan, error, missing = review.build(decisions)
        model['coverage'] = review.coverage(decisions, plan)
        if error:
            model.update(stage='hold', reason=error)
            if missing is not None:
                model.update(rows=[['unknown', missing.source, missing.text, 'Unresolved source']], focus=0)
        else:
            rows = plan.rows
            model['rows'] = [row[:4] for row in rows]
            answers = model['taught']
            result = _step(model, raw, rows, financial_moves, None, disputed, plan,
                           attachment=attachment, match=match, review_stamp=stamp(updated))
            offset = len(updated)-len(financial_moves)
            for i, answer in enumerate(model['taught']):
                answer['pathIndex'] = offset+i
            if 'decimal' in model:
                model['decimalPathIndex'] = offset + len(plan.lessons)
            model.update(taught=answers + model['taught'], path=updated, stamp=stamp(updated))
            if result is not None:
                for answer in answers:
                    result['evidence']['confirmations'].append(answer['role']+' interpretation')
                    result['evidence']['locations'][f'selection {answer["id"]}'] = answer['source']
            return dict(result or view, mapping=model)
    check(editing or not financial_moves, 'This source still needs review before making financial selections.')
    return dict(view, mapping=model)


def offer(view, raw, request=None, attachment=None):
    """Ordinary decisions have priority. Excerpts appear only on explicit local inspection."""
    eligible = (not view.get('ready') and view['trust']['state'] in ('unsupported','insufficient')
                and all(w['kind']=='dispute' for w in view.get('warnings',()))
                and not view['trust']['checkedCharges'] and len(raw) <= 512_000)
    rows = []
    if eligible:
        try:
            rows = _source(raw)
        except (ValueError, RecursionError, ArithmeticError):
            pass
    def has_dispute(entries):
        return any(r[0]=='dispute' or (r[0]=='unknown' and r[4]=='dispute') for r in entries)

    disputed = view['trust']['dispute']=='disputed' or has_dispute(rows)
    roles = {r[0] for r in rows}
    possible = 'item' in roles and bool(roles & {'subtotal','due','closing','total'})
    region = None
    if eligible and (not possible or 'caption' in roles or 'unknown' in roles):
        from . import map_regions
        try:
            if possible and 'caption' not in roles:
                region = map_regions.text_schedule(rows)
            else:
                region = map_regions.discover(raw)
        except (ValueError, ArithmeticError, RecursionError):
            pass
        if not region and not possible:
            from . import map_inspect
            try:
                region = map_inspect.inspect(raw)
            except (ValueError, ArithmeticError, RecursionError, csv.Error):
                pass
        if region:
            rows, regions, context = region
            possible = True
        elif 'caption' in roles:
            possible = False
    disputed = disputed or has_dispute(rows)
    plan = None
    uncertain_notice = False
    pages = []
    wants_teaching = not possible or any(r[0]=='unknown' for r in rows) or bool(region and not regions[0]['options'])
    if eligible and (raw.startswith(b'PK') or wants_teaching):
        from . import teach, teach_source
        try:
            pages=teach_source.capture(raw)
            active, uncertain_notice = teach.alert(pages)
            disputed |= active
            if pages and wants_teaching:
                plan=teach.Statement(pages).build()
        except (ValueError, ArithmeticError, RecursionError, csv.Error):
            pass
        if plan:
            rows=plan.rows
            disputed |= has_dispute(rows)
            possible=True
            region=None
    review = None
    multiple_sheets = raw.startswith(b'PK') and sum(len(page) > 1 for page in pages) > 1
    if multiple_sheets:
        from . import sheet_scope
        if not sheet_scope.legacy_account_statement(pages):
            from .progressive import Review
            candidate = Review(pages, check_sheets=True)
            if not candidate.questions and not candidate.scope_error:
                candidate.scope_error = 'Ask for a clearly labelled service table and final invoice summary.'
            return _progressive(view, raw, request, candidate, disputed, uncertain_notice, attachment)
    if wants_teaching and pages and not plan and (not region or not regions[0]['options']):
        from .progressive import Review
        candidate = Review(pages)
        if candidate.questions:
            review = candidate
    if request is None:
        if plan:
            view['mapOffer']=dict(stamp=_bind(raw,rows,[]),disputed=disputed,table=True,
                                  teaching=True,count=len(plan.schedules),held=False)
        elif region:
            key = 'mapOffer' if regions[0]['options'] else 'inspectOffer'
            view[key] = dict(stamp=_bind(raw,rows,[]),disputed=disputed,table=True,
                             count=len(regions),held=key=='inspectOffer')
        elif possible:
            view['mapOffer'] = dict(stamp=_bind(raw,rows,[]), disputed=disputed,
                                    count=sum(r[0]=='item' for r in rows), held='unknown' in roles)
        if uncertain_notice and not disputed:
            for name in ('mapOffer','inspectOffer'):
                if name in view:
                    view[name]['checkNotice']=True
        if review:
            return _progressive(view, raw, None, review, disputed, uncertain_notice)
        return view
    if review and (not possible or not isinstance(request, dict)
                   or not isinstance(request.get('path'), list) or len(request['path']) > 12
                   or request.get('stamp') != _bind(raw,rows,request['path'])):
        # Previously offered bindings continue to replay against the original
        # reader. Workspace prefers incremental review when both are offered.
        return _progressive(view, raw, request, review, disputed, uncertain_notice, attachment)
    check(possible and type(request) is dict and request.keys() <= {'path','stamp','move','match'})
    match = _match_choice(request)
    path = request.get('path')
    check(type(path) is list and len(path)<=(12 if plan else 3) and request.get('stamp')==_bind(raw,rows,path))
    check('move' not in request or type(request['move']) is list)
    model = dict(disputed=disputed,rows=[r[:4] for r in rows])
    if uncertain_notice and not disputed:
        model['checkNotice']=True
    if region:
        model.update(tables=regions,context=context)
    result = _step(model,raw,rows,path,request.get('move'),disputed,plan,attachment=attachment,match=match)
    return dict(result or view, mapping=model)
