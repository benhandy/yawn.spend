"""Monthly MCA controls. Never infer payment, AI coverage or daily fees."""
from calendar import monthrange
import csv
from datetime import date, timedelta
from hashlib import sha256
from io import StringIO
import re

from evidence.ingest import check, display, money
from .invoice_math import fields
from .provider_json import decode, numeric

RULE = "azure-mca-usd-v1"
ID = r"[A-Za-z0-9][A-Za-z0-9._:-]{0,149}"
BASE = "/providers/Microsoft.Billing/billingAccounts/"
PROPERTIES = """
amountDue azurePrepaymentApplied billedAmount billingProfileDisplayName billingProfileId
creditAmount documentType documents dueDate freeAzureCreditApplied invoiceDate
invoicePeriodEndDate invoicePeriodStartDate isMonthlyInvoice purchaseOrderNumber
specialTaxationType status subTotal taxAmount totalAmount
""".split()


def identifier(value):
    check(isinstance(value, str) and re.fullmatch(ID, value)
          and value.lower() not in {"unknown", "pending", "null", "none", "na", "unassigned"},
          "Use finalized invoice, account, profile, subscription and meter IDs.")
    return value


def boundary(value):
    check(isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T00:00:00(?:\.0+)?Z", value),
          "Request a full invoice month with UTC date boundaries.")
    return date.fromisoformat(value[:10])


def calendar(a, b):
    check(2000 <= a.year and a.day == 1 and b == a.replace(day=monthrange(a.year, a.month)[1]),
          "Use one complete calendar month with an inclusive final date.")


def amount(properties, key):
    value = fields(properties[key], ("currency", "value"))
    check(value["currency"] == "USD", "Keep currencies separate. This check requires USD throughout.")
    return numeric(value["value"])


def invoice(data, raw):
    try:
        fields(data, ("name", "id", "type", "properties"))
        p = fields(data["properties"], PROPERTIES)
        check(data["type"] == "Microsoft.Billing/billingAccounts/invoices" and
              p["documentType"] == "Invoice" and p["isMonthlyInvoice"] is True and p["status"] == "Due",
              "Choose one monthly Azure invoice marked Due. Keep refunds and payments separate.")
        ref = identifier(data["name"])
        path = p["billingProfileId"]
        match = isinstance(path, str) and re.fullmatch(BASE + f"({ID})/billingProfiles/({ID})", path)
        check(match, "Use the original Microsoft billing profile resource ID.")
        account, profile = map(identifier, match.groups())
        check(data["id"] == BASE + account + "/invoices/" + ref,
              "The invoice resource, account and invoice ID must agree.")
        if "documents" in p:
            docs = p["documents"]
            check(isinstance(docs, list) and all(fields(d, ("name", "kind"))["kind"] in
                  ("Invoice", "TaxReceipt") for d in docs), "Separate credit notes and other documents.")
        a, b = map(boundary, (p["invoicePeriodStartDate"], p["invoicePeriodEndDate"]))
        calendar(a, b)
        for key in ("azurePrepaymentApplied", "creditAmount", "freeAzureCreditApplied"):
            check(amount(p, key) == 0, "Prepayments, credits and returns need a separate review.")
        before, tax, total = (amount(p, k) for k in ("subTotal", "taxAmount", "totalAmount"))
        check(before == amount(p, "billedAmount") and before + tax == total == amount(p, "amountDue"),
              "Charges, tax, total or balance differ. Check the original invoice and any adjustments.")
    except KeyError as exc:
        raise ValueError(f"Missing {exc.args[0]}. Request the full Microsoft Invoices Get response.") from None
    return dict(rule=RULE, digest=sha256(raw).hexdigest(), issuer="Microsoft Azure",
                payer=account, profile=profile, ref=ref, start=str(a), end=str(b),
                before=display(before), tax=display(tax), total=display(total))
