"""A monthly invoice cross-check. No fabricated service lines or coverage inference."""
from calendar import monthrange
from datetime import date
from hashlib import sha256
import json
import re

from evidence.ingest import check, display, money
from . import native_cost

RULE = "aws-month-usd-v1"
FIELDS = """AccountId BaseCurrencyAmount BillingPeriod BillSourceAccounts BillSourceAccountsTotalCount
BillType DueDate EinvoiceDeliveryStatus Entity InvoiceFrequency InvoiceId InvoiceType IssuedDate
PaymentCurrencyAmount PurchaseOrderNumber ReceiverRole TaxAuthorityStatus TaxCurrencyAmount""".split()


def invalid_number(_):
    raise ValueError("Request standard JSON without non-finite numbers.")


def unique(pairs):
    result = dict(pairs)
    check(len(pairs) == len(result), "Repeated JSON field. Request a fresh original response.")
    return result


def fields(obj, allowed):
    check(isinstance(obj, dict) and obj.keys() <= set(allowed),
          "Unrecognized invoice fields or adjustments. Request the original single commercial invoice.")
    return obj


def part(block, name):
    values = fields(block[name], ("TotalAmount", "Breakdown"))
    total = money(values["TotalAmount"])
    if "Breakdown" in values:
        items = values["Breakdown"]
        check(isinstance(items, list) and len(items) <= 500 and
              sum(money(fields(row, ("Amount", "Description", "Rate"))["Amount"]) for row in items) == total,
              f"{name} detail differs from its control. Check the issuer’s breakdown.")
    return total


def amounts(obj):
    fields(obj, ("AmountBreakdown", "CurrencyCode", "TotalAmount", "TotalAmountBeforeTax"))
    check(obj["CurrencyCode"] == "USD", "Only USD invoice amounts without exchange qualify.")
    before, total = money(obj["TotalAmountBeforeTax"]), money(obj["TotalAmount"])
    detail = fields(obj["AmountBreakdown"], ("Fees", "Discounts", "Taxes", "SubTotalAmount"))
    tax = part(detail, "Taxes")
    for key in ("Fees", "Discounts"):
        check(key not in detail or part(detail, key) == 0,
              "Fees or discounts need independent itemization. Do not remove them to force a match.")
    check("SubTotalAmount" not in detail or money(detail["SubTotalAmount"]) == before,
          "Subtotal and pretax charges differ. Request adjustment detail.")
    check(before + tax == total, "Pretax plus tax differs from the issuer total. Request a corrected invoice.")
    return tuple(map(display, (before, tax, total)))


def issuer_shape(issuer):
    return (isinstance(issuer, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 &.,'()/-]{0,149}", issuer)
            and issuer == issuer.strip())


def named(issuer):
    return issuer.lower() not in {"unknown", "none", "n/a", "null"}


def finalized_id(ref):
    return (isinstance(ref, str) and re.fullmatch("[A-Za-z0-9][A-Za-z0-9._/-]{0,71}", ref)
            and ref.lower() not in {"none", "unknown", "null", "n/a", "pending"})


def eligible_cost(report):
    """Require the same issuer and invoice constraints in preview as in a matched check."""
    seller = report["seller"]
    return (report["profile"] == native_cost.AWS and report["payer"] == report["account"]
            and report["through"] == report["end"] and report["entity"] in (None, "AWS")
            and (seller is None or (issuer_shape(seller) and named(seller)))
            and finalized_id(report["invoice"]))


def read(raw):
    check(0 < len(raw) <= 200_000, "Use one invoice summary up to 200 KB.")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                          parse_constant=invalid_number)
        fields(data, ("InvoiceSummaries", "NextToken"))
        entries = data["InvoiceSummaries"]
        check("NextToken" not in data and isinstance(entries, list) and len(entries) == 1,
              "Request one complete invoice response without another page.")
        doc = fields(entries[0], FIELDS)
        check(doc["InvoiceType"] == "INVOICE" and doc["BillType"] == "ANNIVERSARY" and
              doc.get("InvoiceFrequency", "RECURRING") == "RECURRING" and
              doc.get("ReceiverRole", "BUYER") == "BUYER" and doc.get("TaxAuthorityStatus", "ISSUED") == "ISSUED",
              "Use a current monthly buyer invoice. Receipts, cancellations and credit memos stay separate.")
        entity = fields(doc["Entity"], ("BillingEntity", "InvoicingEntity"))
        issuer = entity["InvoicingEntity"]
        check(entity["BillingEntity"] == "AWS" and issuer_shape(issuer),
              "Use an AWS invoice with a named issuer. Marketplace billing is separate.")
        check(named(issuer), "Supply a named issuer.")
        payer, ref = doc["AccountId"], doc["InvoiceId"]
        check(isinstance(payer, str) and re.fullmatch("[0-9]{12}", payer) and
              finalized_id(ref),
              "Supply the original payer and finalized invoice ID.")
        if "BillSourceAccounts" in doc or "BillSourceAccountsTotalCount" in doc:
            count = doc["BillSourceAccountsTotalCount"]
            check(type(count) is int and count == 1 and doc["BillSourceAccounts"] == [payer],
                  "Consolidated or different bill sources need separate review.")
        period = fields(doc["BillingPeriod"], ("Year", "Month"))
        year, month = period["Year"], period["Month"]
        check(type(year) is type(month) is int and 2000 <= year <= 9999 and 1 <= month <= 12,
              "Check the invoice year and month.")
        values = amounts(doc["BaseCurrencyAmount"])
        for key in ("PaymentCurrencyAmount", "TaxCurrencyAmount"):
            check(key not in doc or amounts(doc[key]) == values, "Currency views disagree.")
    except (UnicodeError, json.JSONDecodeError, RecursionError, TypeError, OverflowError):
        raise ValueError("Use the original UTF-8 AWS ListInvoiceSummaries JSON response.") from None
    except KeyError as exc:
        raise ValueError(f"Missing {exc.args[0]}. Request the full AWS invoice summary.") from None
    return dict(rule=RULE, digest=sha256(raw).hexdigest(), issuer=issuer, payer=payer, ref=ref,
                start=str(date(year, month, 1)), end=str(date(year, month, monthrange(year, month)[1])),
                before=values[0], tax=values[1], total=values[2])


def compare(invoice, report):
    check(invoice["rule"] == RULE and report["profile"] == native_cost.AWS
          and report["digest"] != invoice["digest"], "Use separate AWS invoice and legacy CUR exports.")
    check(invoice["payer"] == report["payer"] == report["account"],
          "The invoice and usage account must be the same single payer.")
    check(invoice["start"] == report["start"] and invoice["end"] == report["end"] == report["through"],
          "Use every day of the invoice month. Wait for final reporting before comparing.")
    check(report.get("invoice") == invoice["ref"], "The invoice ID must match bill/InvoiceId on every cost row.")
    check(report.get("seller") in (None, invoice["issuer"]) and report.get("entity") in (None, "AWS"),
          "Check the issuer and billing entity in the cost export.")
    return display(money(invoice["before"]) - money(report["total"], aggregate=True))
