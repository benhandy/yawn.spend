"""Last-resort text review stays separate from mapped and multi-file intake."""
from . import headings, regions, tables, text_review


def recover(view, raw, choices):
    """No alternate parse can replace a result, pending answer or contradiction."""
    item = view['items'][0]
    # Only a failure to identify the layout is eligible. A recognized financial
    # document rejected for any other reason keeps the original decision.
    error = item.get('error', '')
    layout = error in (tables.FORMAT, tables.UNRECOGNIZED) or error.endswith((headings._UNSUPPORTED, regions.ALIGN_FIELDS))
    if (not layout or item.get('question') or view.get('ready')
            or view.get('conflict') or view.get('discrepancies')
            or any(k in view for k in ('total', 'partial', 'lines_checked', 'due'))
            or raw.startswith((b'PK', b'%PDF')) or len(raw) > 512000):
        return view
    result = text_review.review(raw, choices)
    if result and view.get('_evidence', {}).get('dispute') != 'disputed':
        return result
    return view


def annotate(view, raw):
    """Warnings are independent of successful arithmetic. Silence proves nothing."""
    if 'warningCoverage' in view:
        return
    report = text_review.notices(raw)
    if report['warnings']:
        view.update(warnings=report['warnings'], warningCoverage=report['coverage'])
        if report['dispute'] == 'disputed' and view.setdefault('_evidence', {}).get('dispute') != 'disputed':
            view['_evidence']['dispute'] = 'disputed'
            view['detail'] = ('A dispute is reported. Confirm what it covers with the issuer. '
                              + view.get('detail','')).strip()
