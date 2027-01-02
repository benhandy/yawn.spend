"""Match a separate, source-corrected export. Never turn a held file into a bill."""
from collections import defaultdict
import hashlib
import json

from evidence.ingest import display, money
from opportunities import intake
from pilot import finance

CHOICES = ("single", "separate")
NO_CONTROL = "Use a fresh source export with its own printed Total. Do not add a total yourself."
MISMATCH = ("The export differs from the source decision or other charges changed. "
            "Recheck the original records. The previous bill is unchanged.")


class Repeated(finance.Hold):
    def __init__(self, case):
        self.case = case
        if "groups" in case:
            super().__init__("Duplicate charges. Check each group against the original ledger before continuing.")
            return
        super().__init__(f"Duplicate charge. Rows {case['first']} and {case['second']} match. "
                         "The export cannot tell us whether both were billed.")


def fingerprint(rows):
    # Ignore order and decimal padding, preserve multiplicity and every other field.
    return hashlib.sha256(json.dumps(sorted(rows), separators=(",", ":")).encode()).hexdigest()


def inspect(raw, extension):
    """Called only in the bounded parser child after a duplicate hold."""
    header, records = finance._read(raw, extension)
    labels = [intake.ALIASES.get(intake.header(label)) for label in header]
    order = [labels.index(field) for field in intake.FIELDS]
    rows = [[str(row[i]) for i in order] for row in records]
    control = None
    if rows[-1][:2] == ["", "Total"]:
        _, _, printed, unit = rows.pop()
        control = money(printed, aggregate=True), unit
    groups = defaultdict(list)
    normalized = []
    for number, (day, name, value, currency) in enumerate(rows, 2):
        key = (day, name, money(value), currency)
        groups[key].append(number)
        normalized.append(key)
    repeats = [key for key in groups if len(groups[key]) > 1]
    if not repeats:
        return None
    if len(repeats) != 1 or len(groups[repeats[0]]) != 2:
        return grouped_case(groups, repeats, control, extension)
    key = repeats[0]
    day, name, amount, currency = key
    if not amount:
        return None  # The two possible outcomes are indistinguishable.
    first, second = groups[key]
    options = {}
    for choice, value in zip(CHOICES, (amount, 2 * amount)):
        candidate = normalized.copy()
        candidate.pop(second - 2)
        candidate[first - 2] = (day, name, value, currency)
        if control and control != (sum(row[2] for row in candidate), currency):
            continue
        if len(set(candidate)) == len(candidate):
            options[choice] = fingerprint(candidate)
    if options:
        return dict(first=first, second=second, day=day, provider=name, currency=currency,
                    amount=finance._amount(display(amount)), options=options, format=extension.upper())


def grouped_case(groups, repeats, control, extension):
    # Validate every row, including those the first duplicate stopped the parser
    # from reaching. Neither this shape check nor its sum can become a preview.
    if len(repeats) > 8 or not control:
        return None
    finance._summary([(day, name, display(value), unit) for day, name, value, unit in groups])
    lower = sum(key[2] for key in groups)
    upper = sum(key[2] * len(numbers) for key, numbers in groups.items())
    if control[1] != repeats[0][3] or not lower <= control[0] <= upper:
        return None
    items = []
    for key in repeats:
        day, name, value, _ = key
        numbers = groups[key]
        if not value or len(numbers) > 9:
            return None
        items.append(dict(day=day, provider=name, amount=finance._amount(display(value)),
                          numbers=numbers, counts=list(range(1, len(numbers) + 1))))
    other = [key for key in groups if len(groups[key]) == 1]
    return dict(groups=items, control=control[0], currency=control[1],
                format=extension.upper(), unchanged=fingerprint(other))


def encode(case, selections):
    """Legacy pair labels or one digit per group in held-source order."""
    if isinstance(selections, str):
        selections = [selections]
    if "groups" not in case:
        if len(selections) == 1 and selections[0] in CHOICES:
            return selections[0]
    elif len(selections) == len(case["groups"]) and all(
            count in [str(n) for n in group["counts"]]
            for group, count in zip(case["groups"], selections)):
        return "".join(selections)
    raise finance.Hold("Choose the confirmed posting count for every group or leave the check open.")


def verify_groups(data, case, choice, rows):
    encode(case, list(choice))
    if data["currency"] != case["currency"] or money(data["total"], aggregate=True) != case["control"]:
        raise finance.Hold(MISMATCH)
    remaining = dict(zip(rows, data["rows"]))
    citations = []
    for group, count in zip(case["groups"], choice):
        target = (group["day"], group["provider"], money(group["amount"]) * int(count), case["currency"])
        row = remaining.pop(target, None)
        if not row:
            raise finance.Hold(MISMATCH)
        citations.append(dict(numbers=group["numbers"], count=int(count), row=row["number"]))
    if fingerprint(list(remaining)) != case["unchanged"]:
        raise finance.Hold(MISMATCH)
    data["resolution"] = dict(choice="groups", groups=citations, format=case["format"])


def verify(data, case, choice):
    if not data["checked"]:
        raise finance.Hold(NO_CONTROL)
    rows = [(r["date"], r["provider"], money(r["amount"]), data["currency"]) for r in data["rows"]]
    if "groups" in case:
        return verify_groups(data, case, choice, rows)
    if fingerprint(rows) != case["options"].get(choice):
        raise finance.Hold(MISMATCH)
    target = (case["day"], case["provider"], money(case["amount"]) * (1 if choice == "single" else 2),
              case["currency"])
    data["resolution"] = dict(choice=choice, first=case["first"], second=case["second"],
                              format=case["format"], row=data["rows"][rows.index(target)]["number"])


def unchanged(saved, incoming):
    # An ordinary re-upload must not remove a prior source decision.
    return {k: v for k, v in saved.items() if k != "resolution"} == incoming or saved == incoming
