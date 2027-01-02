"""Independent acceptance checks. Use only the disposable fictional exercise."""
from calendar import monthrange
import csv
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Run with assertions enabled.")


def digest(data):
    return sha256(data).hexdigest()


def verify(root, results):
    with ZipFile(next(results.glob("monthly-*.zip"))) as archive:
        def obj(name):
            return json.loads(archive.read(name+".json"))

        def rows(name):
            return [json.loads(x) for x in archive.read(name+".jsonl").splitlines()]

        manifest = obj("manifest")
        assert manifest["schema"] == "yawn.monthly.v1" and manifest["currency"] == "USD"
        assert len(set(archive.namelist())) == len(archive.namelist())
        assert set(manifest["files"]) | {"manifest.json"} == set(archive.namelist())
        for name, expected in manifest["files"].items():
            raw = archive.read(name)
            assert len(raw) == expected["bytes"] and digest(raw) == expected["sha256"]
        decisions = rows("decisions")
        assert len(rows("investigations")) == 12
        findings = {e["id"]: e for e in rows("findings")}
        assert len(findings) == 14
        returns = [e["month"][:7] for e in decisions if e["kind"] == "returned"]
        assert sorted(returns) == ["2025-01", "2025-02", "2025-04", "2025-05"]
        closes = [e for e in decisions if e["kind"] == "closed"]
        assert len(closes) == 16
        matches = {}
        for path in root.glob("*/invoice.json"):
            matches[digest(path.read_bytes()), digest((path.parent/"cost.csv").read_bytes())] = path.parent
        assert len(matches) == 14
        distinct = set()
        count = 0
        by_id = {}
        for decision in closes:
            detail = decision["detail"]
            prefix = f'issues/{decision["issue"]}'
            rec = obj(prefix)
            assert rec["inputs"]["source"] == detail["source"]
            assert rec["inputs"]["target"] == detail["target"]
            text = archive.read(prefix+".txt")
            assert digest(text) == detail["document_sha256"]
            assert (results / (rec["identifier"]+".txt")).read_bytes() == text
            receipt, = results.glob(rec["identifier"]+"-close-*.json")
            downloaded = json.loads(receipt.read_text())
            assert downloaded["record"] == detail and downloaded["current_at_download"]
            assert downloaded["decision"] == decision["id"]
            assert downloaded["owner_seat"] == decision["actor"] != detail["reviewer"]
            assert downloaded["workspace"] == manifest["workspace"] == decision["watch_id"]
            peer = findings[detail["response"]]
            assert peer["actor"] == detail["reviewer"] and peer["finding"] == "verified"
            assert peer["basis"]["invoice"] == detail["source"]["invoice"]
            assert peer["basis"]["review"] == rec["review"] == decision["review"]
            evidence = obj(f'reviews/{rec["review"]}/evidence')
            folder = matches[detail["source"]["invoice"], evidence["summary"]["sources"][0]["digest"]]
            assert evidence["watch_id"] == manifest["workspace"]
            assert evidence["summary"]["digest"] == detail["source"]["digest"]
            assert evidence["summary"]["sources"][0]["digest"] == digest((folder/"cost.csv").read_bytes())
            date_key = decision["month"][:7]
            assert folder.name[:7] == date_key
            invoice = json.loads((folder/"invoice.json").read_text(), parse_float=Decimal)
            props = invoice["properties"]
            with (folder/"cost.csv").open() as f:
                source = list(csv.DictReader(f))
            saved = rows(f'reviews/{rec["review"]}/rows')
            assert len(source) == len(saved)
            dates = set()
            ai = total = Decimal(0)
            for i, (a, b) in enumerate(zip(source, saved), start=2):
                when = date.fromisoformat(a["date"])
                dates.add(when.day)
                assert str(when)[:7] == date_key and a["invoiceId"] == invoice["name"]
                assert a["billingAccountId"] == "CEDAR-427" and a["billingProfileId"] == "BP-444"
                cost = Decimal(a["costInBillingCurrency"])
                total += cost
                if a["meterCategory"] == "Azure OpenAI":
                    ai += cost
                assert (b[0], b[2], b[3], Decimal(b[5])) == (i, when.day, a["meterId"], cost)
            assert dates == set(range(1, monthrange(when.year, when.month)[1]+1))
            assert total == props["subTotal"]["value"]
            tax = Decimal(props["taxAmount"]["value"])
            assert total+tax == props["totalAmount"]["value"]
            calculated = dict(ai=ai, total=total, tax=tax, payable=total+tax, target=Decimal(detail["target"]))
            assert detail["source"]["gap"] == "0"
            for k in ("ai", "total", "tax", "payable"):
                assert Decimal(detail["source"][k]) == calculated[k]
            by_id[decision["id"]] = (date_key, calculated, detail)
            if rec["review"] not in distinct:
                count += len(source)
            distinct.add(rec["review"])
        assert count == 1278 and len(distinct) == 14
        print(len(manifest["files"]), "manifested files,", count, "cost coordinates,", len(closes),
              "historical and current report/receipt pairs verified.")
        for name, n, actual, tax in (("first-year", 12, 1605050, 136980),
                                     ("tax-year", 14, 1605050, 137105),
                                     ("final-year", 16, 1603550, 137105)):
            annual = json.loads((results/(name+".json")).read_text())
            expected = {e["month"][:7]: e["id"] for e in closes[:n]}
            assert [m["month"] for m in annual["months"]] == sorted(expected)
            sums = {k: Decimal(0) for k in ("total", "ai", "tax", "payable", "target", "below", "excess")}
            over = 0
            for month in annual["months"]:
                assert expected[month["month"]] == month["decision"]
                period, control, detail = by_id[month["decision"]]
                assert period == month["month"] and detail["identifier"] == month["issue"]
                assert detail["document_sha256"] == month["issued_sha256"]
                assert detail["source"]["invoice"] == month["invoice_sha256"]
                assert detail["source"]["digest"] == month["source_sha256"]
                for k in control:
                    assert Decimal(month[k]) == control[k]
                    sums[k] += control[k]
                delta = control["ai"]-control["target"]
                over += int(delta > 0)
                sums["excess" if delta > 0 else "below"] += abs(delta)
            sums.update(variance=sums["ai"]-sums["target"], over_months=over)
            assert sums == {k: Decimal(v) for k, v in annual["totals"].items()}
            assert (sums["ai"], sums["tax"], sums["total"], sums["target"]) == (actual, tax, 1712250, 1598900)
            print(name, "· AI", actual, "· above target", sums["variance"], "· tax", tax, "· gross", sums["payable"])


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
