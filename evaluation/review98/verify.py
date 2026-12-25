"""Score the frozen cases through the import, story and paged evidence path."""
from decimal import Decimal
from types import SimpleNamespace
from .panel import cases
from enterprise import delivery, full_bill, full_history, month_story as stories


def score(raw, previous, document):
    try:
        r = full_bill.read(raw)
    except ValueError:
        return {"status": "hold", "ai_rows": []}
    prior = SimpleNamespace(pk=1, summary=full_bill.read(previous)) if previous else None
    status, invoice, difference = "ok", None, None
    if document:
        try:
            doc = delivery.control(document, r["provider"])
            difference = full_history.compare_invoice(r, doc)
            invoice = doc
        except ValueError:
            status = "invoice-hold"
    result = stories.findings(r, invoice, prior)
    items = {f["key"]: f for f in result["items_list"]}
    rows = []
    for finding in items.values():
        for report in [r] + ([prior.summary] if finding.get("previous") else []):
            page, amounts = None, []
            while True:
                data = stories.evidence(report, finding, report["pages"].__getitem__, page)
                for coordinate, *_, value in data["records"]:
                    amounts.append(Decimal(value))
                    if finding["key"] == "ai":
                        rows.append(int(coordinate.split()[-1]))
                page = data["more"]
                if page is None:
                    break
            assert len(amounts) == data["count"]
            assert sum(amounts) == sum(Decimal(g["amount"]) for g in stories.groups(report, finding))
    assert ("invoice" in items) == bool(invoice)
    change = result["movement"]["change"] if "change" in items else None
    return dict(status=status, ai_rows=rows, difference=difference, change=change,
                **{k: r[k] for k in ("ai", "total", "unknown", "exception")})


def verify():
    failed = []
    for n, (name, raw, previous, document, expected) in enumerate(cases(), 1):
        actual = score(raw, previous, document)
        for key, want in expected.items():
            got = actual.get(key)
            if got == want:
                continue
            if key == "ai" and want is None and not actual.get("ai_rows") and got == "0":
                continue
            if key != "status" and isinstance(got, str) and want is not None and Decimal(got) == Decimal(want):
                continue
            print(name, key, str(want)[:90], str(got)[:90])
            failed.append(name)
    print(f"{n-len(set(failed))}/{n} fictional reviews")
    assert not failed and n == 62


if __name__ == "__main__":
    verify()
