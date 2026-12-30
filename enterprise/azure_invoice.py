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


def ai_namespace(resource, consumed):
    """Read ALL namespace segments. No provider segment means no such evidence."""
    path = resource.casefold().split("/")
    namespaces = [path[i+1] if i+1 < len(path) else "" for i, part in enumerate(path) if part == "providers"]
    if consumed:
        namespaces.append(consumed.casefold())
    return all(value == "microsoft.cognitiveservices" for value in namespaces)


def measured(row, cost):
    """Check the reported USD effective rate. Never back-solve a unit price."""
    quantity, price = row.get("quantity"), row.get("effectiveprice")
    if not quantity or not price:
        return
    q, p = money(quantity), money(price)
    check(q * p == cost * money("1"),
          "Quantity times effective price differs from the reported cost. Check units, rounding and pricing terms.")
    unit = row.get("unitofmeasure", "")
    if q and cost and re.fullmatch(r"(?:1(?:K|M)? )?(?:Tokens?|Units?|Requests?|Hours?)", unit, re.I):
        return [quantity, unit, price]


def amount(properties, key):
    value = fields(properties[key], ("currency", "value"))
    check(value["currency"] == "USD", "Keep currencies separate. This check requires USD throughout.")
    return numeric(value["value"])


def check_invoice_shape(data):
    """Give a specific repair without echoing untrusted JSON keys or values."""
    if not isinstance(data, dict):
        raise ValueError("Choose one Azure invoice object.")
    if "responses" in data:
        raise ValueError("This is an API example wrapper. Supply the original invoice response for the export month.")
    p = data.get("properties")
    if not isinstance(p, dict):
        raise ValueError("Missing invoice properties. Use the Microsoft Invoices Get JSON.")
    check("rebillDetails" not in p, "Rebilling details need separate review with the original and replacement invoices.")
    check(not any("discount" in k.lower() or "adjustment" in k.lower() for k in p),
          "Discounts or adjustments need a separate review. Keep all original charges intact.")
    needed = ("documentType", "isMonthlyInvoice", "status", "billingProfileId", "invoicePeriodStartDate",
              "invoicePeriodEndDate", "azurePrepaymentApplied", "creditAmount", "freeAzureCreditApplied",
              "subTotal", "taxAmount", "totalAmount", "billedAmount", "amountDue")
    missing = [key for key in needed if key not in p]
    check(not missing, "Missing " + ", ".join(missing) + ". Request the full Microsoft Invoices Get response.")


def invoice(data, raw):
    check_invoice_shape(data)
    try:
        fields(data, ("name", "id", "type", "properties"))
        p = fields(data["properties"], PROPERTIES)
        check(data["type"] == "Microsoft.Billing/billingAccounts/invoices" and
              p["documentType"] == "Invoice" and p["isMonthlyInvoice"] is True and p["status"] == "Due",
              "Choose one monthly Azure invoice marked Due. Keep refunds and payments separate.")
        ref = identifier(data["name"])
        path = p["billingProfileId"]
        match = isinstance(path, str) and re.fullmatch(re.escape(BASE) + f"({ID})/billingProfiles/({ID})", path)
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
        check(before == amount(p, "billedAmount"), "Billed amount differs from subtotal. Check invoice adjustments.")
        check(before + tax == total, "Subtotal plus tax differs from invoice total. Check all adjustments.")
        check(total == amount(p, "amountDue"), "Amount due differs from invoice total. Check payments and credits separately.")
    except KeyError as exc:
        raise ValueError(f"Missing {exc.args[0]}. Request the full Microsoft Invoices Get response.") from None
    return dict(rule=RULE, digest=sha256(raw).hexdigest(), issuer="Microsoft Azure",
                payer=account, profile=profile, ref=ref, start=str(a), end=str(b),
                before=display(before), tax=display(tax), total=display(total))


REQUIRED = set("""
invoiceId billingAccountId billingProfileId billingPeriodStartDate billingPeriodEndDate date
SubscriptionId meterId meterCategory publisherType chargeType billingCurrency pricingModel
costInBillingCurrency
""".lower().split())
EMPTY = set("""
previousInvoiceId resellerName resellerMpnId reservationId reservationName costAllocationRuleName
benefitId benefitName priceFactors supplementalChargeDetails term
""".lower().split())
OPTIONAL = set("""
billingAccountName billingProfileName invoiceSectionId invoiceSectionName costCenter
servicePeriodEndDate servicePeriodStartDate serviceFamily productOrderId productOrderName
consumedService meterName meterSubCategory meterRegion ProductId ProductName subscriptionName
publisherId publisherName resourceGroupName ResourceId resourceLocation location effectivePrice
quantity unitOfMeasure pricingCurrency costInPricingCurrency costInUsd paygCostInBillingCurrency
paygCostInUsd exchangeRatePricingToBilling exchangeRateDate isAzureCreditEligible serviceInfo1
serviceInfo2 additionalInfo tags PayGPrice frequency unitPrice provider
""".lower().split())


def day(value):
    if re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", value):
        m, d, y = value.split("/")
        return date(int(y), int(m), int(d))
    check(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value),
          "Use Azure dates in YYYY-MM-DD or MM/DD/YYYY format.")
    return date.fromisoformat(value)


def read_cost(raw, *, max_rows=500):
    check(type(max_rows) is int and 1 <= max_rows <= 4096, "Use a supported cost record limit.")
    check(0 < len(raw) <= 1_000_000, "Use an uncompressed Azure actual cost CSV up to 1 MB.")
    try:
        reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        headers = [h.lower() for h in next(reader, [])]
        check(len(set(headers)) == len(headers) and REQUIRED <= set(headers) <= REQUIRED | OPTIONAL | EMPTY,
              "Request Azure MCA actual costs with invoice, account, profile, subscription, meter, dates and USD charges. "
              "Unknown or repeated columns need separate review.")
        seen, meters, lines, total = set(), set(), [], 0
        for n, values in enumerate(reader, 2):
            check(n <= max_rows + 1, f"Check row {n}. Use up to {max_rows} complete, single-line records. "
                  "Keep the original intact and use a larger review tool for this export.")
            check(reader.line_num == n and len(values) == len(headers),
                  f"Check row {n}. Request one complete line with every column.")
            r = dict(zip(headers, values))
            check(not any(r.get(k) for k in EMPTY) and r["chargetype"] == "Usage"
                  and r["publishertype"] == "Microsoft" and r["pricingmodel"] == "OnDemand"
                  and r.get("frequency", "UsageBased") == "UsageBased",
                  f"Row {n} needs first-party on-demand usage. Keep reservations, credits and marketplace items separate.")
            check(r["billingcurrency"] == r.get("pricingcurrency", "USD") == "USD",
                  f"Check currency on row {n}. Use USD without conversions.")
            check(r.get("provider", "Azure") == "Azure",
                  f"Provider on row {n} differs from Azure. Request a first-party Azure export.")
            resource = r.get("resourceid")
            if resource:
                arm = re.fullmatch(r"/subscriptions/([^/]+)/.+", resource, re.IGNORECASE)
                check(arm and arm[1].lower() == r["subscriptionid"].lower() and
                      resource.lower().count("/subscriptions/") == 1,
                      f"Check the resource subscription on row {n} against the subscription ID.")
            cost = money(r["costinbillingcurrency"])
            check(all(money(r[key]) == cost for key in ("costinpricingcurrency", "costinusd") if key in r)
                  and money(r.get("exchangeratepricingtobilling", "1")) == money("1"),
                  f"Pricing views differ on row {n}. Check adjustments or exchange rates.")
            start, end, when = map(day, (r["billingperiodstartdate"], r["billingperiodenddate"], r["date"]))
            calendar(start, end)
            check(start <= when <= end, f"Row {n} falls outside the billing month.")
            service = r["metercategory"]
            if service == "Azure OpenAI":
                try:
                    measured(r, cost)
                except ValueError as exc:
                    raise ValueError(f"Row {n} · {exc}") from None
                check(ai_namespace(resource or "", r.get("consumedservice")),
                      f"Row {n} conflicts with the Azure OpenAI resource provider. Check the meter.")
            check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 &()._/-]{0,99}", service) and service == service.strip()
                  and service.lower() not in ("unknown", "null", "none", "n/a"), f"Check the meter category on row {n}.")
            scope = dict(payer=identifier(r["billingaccountid"]), profile=identifier(r["billingprofileid"]),
                         ref=identifier(r["invoiceid"]), subscription=identifier(r["subscriptionid"]),
                         service=service, start=str(start), end=str(end))
            if not lines:
                first = scope
            check(first == scope, f"Row {n} changes the month, invoice, account, profile, subscription or meter category.")
            meter = identifier(r["meterid"])
            key = (when, meter.lower())
            check(key not in seen, f"Repeated day and meter on row {n}. Check for overlapping usage before comparing.")
            seen.add(key)
            meters.add(meter.lower())
            total += cost
            lines.append(dict(number=n, day=str(when), meter=meter, amount=display(cost)))
    except (UnicodeError, csv.Error):
        raise ValueError("Request the original UTF-8, comma-separated cost file.") from None
    check(lines, "No Azure usage rows found.")
    for i in range(end.day):
        expected = start + timedelta(days=i)
        check(all((expected, meter) in seen for meter in meters),
              f"Missing a meter on {expected}. Request every day for each meter. A gap cannot establish zero usage.")
    return dict(first, lines=lines, cost=display(total), digest=sha256(raw).hexdigest())


def match(doc, report):
    names = dict(payer="billing account", profile="billing profile", ref="invoice ID",
                 start="period start", end="period end")
    conflicts = [label for k, label in names.items() if doc[k] != report[k]]
    check(not conflicts, "Different " + ", ".join(conflicts) +
          ". Choose the invoice for this export’s billing profile and UTC month. Equal amounts cannot identify a bill.")
    return display(money(doc["before"]) - money(report["cost"], aggregate=True))


def compare(raw_invoice, raw_csv):
    doc = invoice(decode(raw_invoice), raw_invoice)
    report = read_cost(raw_csv)
    return dict(before=doc["before"], tax=doc["tax"], total=doc["total"],
                cost=report["cost"], delta=match(doc, report))
