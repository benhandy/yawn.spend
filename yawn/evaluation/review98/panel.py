"""Fictional control schedules and signed answers. No application code or parser."""
import csv
from datetime import date, timedelta
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from evaluation.files97.panel import AZ, CUR

ROOT = Path(__file__).resolve().parents[1]
DAY = timedelta(days=1)
DIRECT = tuple(range(3, 91, 3))  # Second item of each April triple, after the heading.


def month(azure, number=4, daily=("2", "10", "3"), member=None):
    """Storage, direct and an unverified label, in that order each day."""
    start = date(2025, number, 1)
    end = date(2025, number + 1, 1)
    invoice = ("G98000" if azure else "9800000") + f"{number:02}25"
    names = (("Storage", "Azure OpenAI", "Azure OpenAI Archive") if azure else
             ("AmazonS3", "AmazonBedrock", "AmazonBedrockArchive"))
    rows = []
    for offset in range((end - start).days):
        day = start + DAY * offset
        for idx, (name, price) in enumerate(zip(names, daily)):
            if azure:
                values = [invoice, "CEDAR-427", "BP-444", start, end-DAY, day, member or "SUB-30",
                          f"METER-{idx}", name, "Microsoft", "Usage", "USD", "OnDemand", price]
                rows.append(dict(zip(AZ[:14], values)))
            else:
                values = [f"sample-{number}-{offset}-{idx}", "111111111111", f"{start}T00:00:00Z",
                          f"{end}T00:00:00Z", member or "111111111111", name, "Usage",
                          f"{day}T00:00:00Z", f"{day+DAY}T00:00:00Z", "USD", price, invoice,
                          "AWS", "Amazon Web Services, Inc."]
                rows.append(dict(zip(CUR, values)))
    return rows


def render(rows):
    if rows is None:
        return None
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def invoice(azure, before=450, issue=None):
    # Use only the old synthetic document shapes. Tax is independently stated at USD 37.
    if azure:
        doc = json.loads((ROOT / "multi95/example/azure.json").read_bytes())
        doc["name"] = "G980000425"
        doc["id"] = doc["id"].replace("G95000425", doc["name"])
        props = doc["properties"]
        for key, value in (("billedAmount", before), ("subTotal", before), ("taxAmount", 37),
                           ("totalAmount", before+37), ("amountDue", before+37)):
            props[key]["value"] = value
        if issue == "missing-tax":
            del props["taxAmount"]
        elif issue == "cross-account":
            props["billingProfileId"] = props["billingProfileId"].replace("BP-444", "BP-445")
        elif issue == "period":
            props.update(invoicePeriodStartDate="2025-06-01T00:00:00Z", invoicePeriodEndDate="2025-06-30T00:00:00Z")
        elif issue == "contradiction":
            props["totalAmount"]["value"] = before
        elif issue == "reissued":
            props["rebillDetails"] = {"invoiceDocumentId": "G00000999"}
        elif issue == "discount":
            props["freeAzureCreditApplied"]["value"] = 5
    else:
        doc = json.loads((ROOT / "invoice94/example/invoice.json").read_bytes())
        summary = doc["InvoiceSummaries"][0]
        summary["InvoiceId"] = "98000000425"
        amounts = summary["BaseCurrencyAmount"]
        amounts.update(TotalAmountBeforeTax=str(before), TotalAmount=str(before+37))
        parts = amounts["AmountBreakdown"]
        parts.update(SubTotalAmount=str(before), Taxes={"TotalAmount": "37"})
        if issue == "missing-tax":
            del parts["Taxes"]
        elif issue == "cross-account":
            summary["AccountId"] = "222222222222"
        elif issue == "period":
            summary["BillingPeriod"]["Month"] = 6
        elif issue == "contradiction":
            parts["SubTotalAmount"] = str(before+37)
        elif issue == "reissued":
            summary["InvoiceId"] = "98000000426"
        elif issue == "discount":
            parts["Discounts"] = {"TotalAmount": "5"}
    return json.dumps(doc, sort_keys=True).encode()


def answer(ai="300", total="450", unknown="90", exception="0", change=None,
           difference=None, ai_rows=DIRECT, status="ok"):
    return dict(status=status, ai=ai, total=total, unknown=unknown, exception=exception,
                change=change, difference=difference, ai_rows=list(ai_rows))


def cases():
    for azure in (True, False):
        prefix = "azure-" if azure else "aws-"
        now = month(azure)
        march = month(azure, 3, ("12", "8", "3"))
        bill = invoice(azure)
        cost = "costInBillingCurrency" if azure else "lineItem/UnblendedCost"
        kind = "chargeType" if azure else "lineItem/LineItemType"
        ccy = "billingCurrency" if azure else "lineItem/CurrencyCode"
        stamp = "date" if azure else "lineItem/UsageStartDate"
        ref = "invoiceId" if azure else "bill/InvoiceId"

        def case(name, expected, current=now, prior=None, document=None):
            return prefix + name, render(current), render(prior), document, expected

        yield case("opposite-trends", answer(change="52", difference="0"), prior=march, document=bill)
        yield case("higher-invoice", answer(difference="13"), document=invoice(azure, 463))
        yield case("lower-invoice", answer(difference="-37"), document=invoice(azure, 413))
        yield case("longer-prior", answer(change="-10"), prior=month(azure, 3))
        yield case("no-prior", answer())
        yield case("nonadjacent", answer(), prior=month(azure, 2))
        yield case("different-scope", answer(), prior=month(azure, 3, member="SUB-99" if azure else "222222222222"))
        yield case("incomplete-prior", answer(), prior=march[:-1])
        yield case("reported-zero", answer("0", "150", change="-248"), month(azure, daily=("2", "0", "3")), march)
        yield case("precision", answer("300.00000000003", "450.00000000003", change="52.00000000003",
                                       difference="-0.00000000003"),
                   month(azure, daily=("2", "10.000000000001", "3")), march, bill)
        yield case("label-only", answer("0", "90", ai_rows=[]), now[2::3])
        yield case("reverse", answer(ai_rows=range(3, 91, 3)), now[::-1])
        yield case("rotate", answer(ai_rows=range(2, 90, 3)), now[1:] + now[:1])
        for issue in ("missing-tax", "cross-account", "period", "contradiction", "reissued", "discount"):
            yield case(issue, answer(status="invoice-hold"), document=invoice(azure, issue=issue))
        yield case("partial-direct", answer("290", "440", ai_rows=DIRECT[:-1], status="invoice-hold"),
                   now[:-2] + now[-1:], march, bill)
        yield case("partial-other", answer(total="447", unknown="87", status="invoice-hold"),
                   now[:-1], march, bill)
        refund = now[1] | {cost: "-4.25", kind: "Refund"}
        if azure:
            refund["meterId"] = "METER-R"
        else:
            refund["identity/LineItemId"] = "refund"
        yield case("refund", answer(total="445.75", exception="-4.25", status="invoice-hold"),
                   now + [refund], march, bill)
        if azure:
            market = now[1] | {"meterId": "METER-X", "publisherType": "Marketplace"}
            yield case("marketplace", answer(total="460", exception="10", status="invoice-hold"),
                       now + [market], march, bill)
        else:
            credit = refund | {"identity/LineItemId": "credit", kind: "Credit", cost: "-1.75"}
            tax = refund | {"identity/LineItemId": "tax", kind: "Tax", cost: "6"}
            yield case("offsetting-postings", answer(status="invoice-hold"),
                       now + [refund, credit, tax], march, bill)

        held = answer(None, None, None, None, ai_rows=[], status="hold")
        yield case("duplicate", held, now + [now[1]])
        yield case("overlap", held, now + now[-10:])
        yield case("changed-duplicate", held, now + [now[28] | {cost: "42"}])
        yield case("unsupported-basis", held, [r | {"AmortizedCost": "100"} for r in now])
        for name, column, value in (("currency", ccy, "CAD"), ("identifier", ref, "1234567890"),
                                    ("missing-date", stamp, ""), ("negative-usage", cost, "-10")):
            yield case(name, held, now[:-1] + [now[-1] | {column: value}])


def digest():
    result = sha256()
    for name, current, prior, doc, expected in cases():
        for part in (name.encode(), current, prior or b"", doc or b"", json.dumps(expected, sort_keys=True).encode()):
            result.update(len(part).to_bytes(8, "big"))
            result.update(part)
    return result.hexdigest()


if __name__ == "__main__":
    print(digest())
