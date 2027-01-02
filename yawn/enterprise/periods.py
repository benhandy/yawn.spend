"""One comparable series per business. All selections refer to current immutable IDs."""
from django.http import Http404
from pilot import finance, store

MAX_PERIODS = 36


class Unequal(finance.Hold):
    """Only an optional, temporary duration worksheet is available."""


def same_scope(a, b):
    left, right = a.get("identity"), b.get("identity")
    return left == right or bool(left and right and all(left[k] == right[k] for k in ("account", "scope")))


def inspectable(data, history):
    aliases = {}
    if not history:
        return False
    for prior in history:
        if (not same_scope(prior.data, data) or prior.data["currency"] != data["currency"] or
                not (data["start"] > prior.data["end"] or data["end"] < prior.data["start"])):
            return False
        for row in prior.data["rows"] + data["rows"]:
            name = row["provider"]
            if aliases.setdefault(name.casefold(), name) != name:
                return False
    return True


def validate(data, history):
    """Apply the engine's comparison holds to every possible new pair."""
    matching = None
    for prior in history:
        if not same_scope(prior.data, data):
            raise finance.Hold("Keep the same source identifiers, account and service across all statements. "
                               "Use a separate workspace for a different series.")
        if (prior.data["start"], prior.data["end"]) == (data["start"], data["end"]):
            if prior.data["currency"] != data["currency"]:
                raise finance.Hold("Keep the original currency when correcting a period.")
            matching = prior
        else:
            days = (prior.end - prior.start).days + 1
            if len({row["date"] for row in data["rows"]}) != days:
                hold = Unequal if inspectable(data, history) else finance.Hold
                raise hold(
                    f"Choose a complete export with the same number of calendar days "
                    f"as the saved period ({days}). Keep unequal months separate. "
                    "Do not trim a bill or add zeroes to make it fit.")
            finance.review(prior.data, data)
    if matching is None and len(history) >= MAX_PERIODS:
        raise finance.Hold("This local workspace holds 36 periods. No history was removed.")
    return matching


def resolve(history, ids):
    index = {str(row.pk): row for row in history}
    if not 1 <= len(ids) <= 2 or any(key not in index for key in ids):
        raise store.Conflict
    rows = [index[key] for key in ids]
    if len(rows) == 2 and rows[0].end >= rows[1].start:
        raise store.Conflict
    return rows


def select(history, query, pk=None):
    if pk is not None:
        try:
            return resolve(history, [str(pk)])
        except store.Conflict:
            raise Http404 from None
    if "earlier" in query or "later" in query:
        if any(len(query.getlist(field)) != 1 for field in ("earlier", "later")):
            raise store.Conflict
        return resolve(history, [query["earlier"], query["later"]])
    return history[:2][::-1]
