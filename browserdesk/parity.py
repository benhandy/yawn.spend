"""CPython differential sample for the browser. Independent known amounts live in test_engine."""
from datetime import datetime, timedelta, timezone
import gzip
import json

from browserdesk.test_engine import CHARGE, HEADER, ROOT, source
from browserdesk.engine import dispatch
from enterprise.agent_math import ASTER
from pilot.test_finance import workbook


def cases():
    def review(*files, **kwargs):
        return dict(op="review", files=list(files), **kwargs)

    def fixture(name):
        path = ROOT / name
        return source(path.read_bytes(), path.suffix[1:])

    first = fixture("examples/enterprise-v1/previous.csv")
    latest = fixture("examples/enterprise-v1/current.xlsx")
    yield review(first)
    yield review(latest, first)
    yield review(latest, first, sameScope=True)
    yield review(first, first, sameScope=True)
    yield review(source((HEADER + CHARGE).replace(",", "\t"), "tsv"))
    yield review(source('[{"date":"2025-02-01","provider":"North",'
                        '"amount":999999999999999.123456789012,"currency":"USD"}]', "json"))
    gz = gzip.compress((HEADER + CHARGE).encode())
    yield review(source(gz, "csv.gz"))
    yield review(source(gz + gz, "csv.gz"))
    for suffix in [CHARGE, ",Total,2.11,USD", CHARGE.replace("USD", "EUR"), CHARGE.replace("01-01", "01-03")]:
        yield review(source(HEADER + CHARGE + suffix))
    for name in ["native93/example/cur.csv", "native93/example/focus.csv", "native93/example/statement.csv",
                 "multi95/example/claude.json", "multi95/example/openai.json"]:
        yield review(fixture("evaluation/" + name))
    for folder, name, invoice in [("invoice94", "cost", "invoice"), ("multi95", "azure", "azure")]:
        base = "evaluation/" + folder + "/example/"
        yield review(fixture(base + name + ".csv"), invoice=fixture(base + invoice + ".json"))
        yield review(fixture(base + name + ".csv"),
                     invoice=source(gzip.compress((ROOT / (base + invoice + ".json")).read_bytes()), "json.gz"))
    for book in [workbook(), workbook(title="Daily costs"), workbook(formula="<f>1</f>"), workbook(title="Payments"), workbook(second=True)]:
        yield review(source(book, "xlsx"))
    yield dict(op="reopen", saved=json.dumps(dict(version=1, files=[latest, first])))
    yield dict(op="reopen", saved=json.dumps(dict(version=1, files=[source(gz, "csv.gz")])))
    for growth in (-100, 0, 25, 50, 100):
        yield dict(op="capacity", growth=growth, plan=dict(ASTER, matched=True))
    today = datetime.now(timezone.utc).date()
    for amounts, limit in [([100] * 14, "2800"), ([100] + [0] * 13, "100"), ([95] + [0] * 13, "100"),
                           ([20] * 13 + [300], "1000"), ([999999999999] * 14, "0.01")]:
        rows = (f"{today - timedelta(days=14-i)},North,{value},USD\n" for i, value in enumerate(amounts))
        yield review(source(HEADER + "".join(rows)),
                     budget=dict(end=str(today + timedelta(days=15)), limit=limit, matched=True))


if __name__ == "__main__":
    print(json.dumps([[sample, dispatch(sample)] for sample in cases()], allow_nan=False))
