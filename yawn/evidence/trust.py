"""Verification is scoped to a fact. A preview is never a payment instruction."""
from . import tables


def classify(view):
    items = view['items']
    problem = view.get('conflict') or view.get('discrepancies') or view.get('residual') is not None
    pending = any(i.get('question') for i in items)
    errors = {i['error'] for i in items if i.get('error')}
    reviewable = bool(view.get('ready') and not pending and not errors)
    checked = bool(reviewable and not problem and view.get('reconciled') is True
                   and view.get('total') is not None and view.get('currency'))
    due = checked and view.get('due') is not None and view.get('due_authority') != 'printed only'
    facts = view.pop('_evidence', {})
    dispute = facts.pop('dispute', 'not_disclosed' if checked else 'unknown')
    if view.get('contested'):
        dispute = 'disputed'
    if problem:
        state = 'discrepancy'
    elif pending:
        state = 'clarification'
    elif due:
        state = 'verified'
    elif checked or 'partial' in view or 'total' in view or view.get('lines_checked'):
        state = 'partial'
    elif errors & {tables.VALUES, tables.SIZE, tables.VISIBLE}:
        state = 'invalid'
    elif errors & {tables.FLAT, tables.FORMAT, tables.CELL, tables.MERGE}:
        state = 'unsupported'
    else:
        state = 'insufficient'
    for key in ('payments', 'tax', 'credits', 'allocation', 'account', 'period', 'invoice'):
        facts.setdefault(key, 'unknown')
    facts.update(charges='verified' if checked or 'checkedItemSum' in view else 'conflict' if problem else
                 'reported' if 'total' in view else 'unknown',
                 balance='verified' if due else 'printed' if 'printedDue' in view else 'unknown',
                 currency='reported' if view.get('currency') else 'unknown')
    # A subtotal can check service charges without proving a final balance.
    checked_items = bool(reviewable and not problem and 'checkedItemSum' in view
                         and view['checkedItemSum'] == view.get('total') and view.get('currency'))
    if problem:
        view['ready'] = False
    return dict(version=1, state=state, dispute=dispute, facts=facts, reviewable=reviewable,
                checkedCharges=checked or checked_items, checkedBalance=due, paymentAuthorized=False)
