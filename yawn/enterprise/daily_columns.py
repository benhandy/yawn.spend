"""A closed vocabulary for one-account daily totals. Never infer from values."""
import csv
from io import StringIO
import re

HEADINGS = {
    "date": ("date", "usage date", "day", "billing date"),
    "scope": ("scope", "account", "account id", "project"),
    "unit": ("unit", "currency"),
    "amount": ("amount", "cost", "usage", "spend", "daily total"),
}
ALIAS = {word: key for key, words in HEADINGS.items() for word in words}


def records(text, *, canonical):
    """Require exactly one mapping. Scheduled readers retain their agreed schema."""
    for delimiter in ((",",) if canonical else (",", ";", "\t")):
        reader = csv.reader(StringIO(text, newline=""), delimiter=delimiter, strict=True)
        try:
            header = next(reader, [])
        except csv.Error:
            continue
        if len(header) != len(HEADINGS):
            continue
        if canonical:
            fields = header
        else:
            fields = [ALIAS.get(value.strip(" ").lower().replace("_", " "))
                      if re.fullmatch("[A-Za-z_ ]{1,64}", value) else None for value in header]
        if (canonical and fields != list(HEADINGS)) or set(fields) != set(HEADINGS):
            continue
        order = [fields.index(field) for field in HEADINGS]
        for number, row in enumerate(reader, 2):
            if len(row) != len(order) or reader.line_num != number:
                raise ValueError(f"Check row {number}. Use four columns on one line per day.")
            yield [row[i] for i in order]
        return
    raise ValueError("Use exactly these columns in order — date,scope,unit,amount." if canonical else
                     "Use one date, account, unit and amount column. Remove ambiguous headings at the source.")
