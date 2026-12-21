"""Order pending questions and keep a tab's answers tied to the original bytes.

The digest detects accidental replay, never establishes a financial event or
grants authority. Ordinary review still parses and checks every accepted input.
"""
import json
from hashlib import sha256

from evidence.ingest import check


# Each attachment's reader exposes its earliest unmet prerequisite. Across
# attachments, establish scope before interpreting amounts and linking payments.
_ORDER = ('sheet', 'invoice', 'heading', 'dates', 'amount', 'scale', 'numbers', 'summaryNumbers',
          'credit', 'link', 'payment', 'association')


def _stamp(raw, prior, key, value):
    context = json.dumps([prior, key, value], ensure_ascii=True, separators=(',', ':'))
    return sha256(b'answer-v1\0' + sha256(raw).digest() + context.encode()).hexdigest()


def validate(files, choices, bindings):
    """Undo removes a suffix. A changed earlier answer invalidates its dependants."""
    check(type(bindings) is dict and bindings.keys() == choices.keys())
    for index, group in choices.items():
        check(index in {str(i) for i in range(len(files))})
        stamps = bindings[index]
        check(type(stamps) is dict and stamps.keys() == group.keys())
        prior = []
        for key, value in group.items():
            check(stamps[key] == _stamp(files[int(index)], prior, key, value))
            prior.append((key, value))


def prepare(view, files, choices):
    pending = []
    for i, (item, raw) in enumerate(zip(view['items'], files)):
        question = item.get('question')
        if not question:
            continue
        key = question['key']
        prior = list(choices.get(str(i), {}).items())
        for option in question['options']:
            option['binding'] = _stamp(raw, prior, key, option['value'])
        pending.append((_ORDER.index(key) if key in _ORDER else len(_ORDER), i))
    if pending:
        view['nextQuestion'] = min(pending)[1]
