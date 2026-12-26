"""Versioned, exact billing labels. Infrastructure use remains unattributed."""
import re
from datetime import datetime, timedelta

from evidence.ingest import check, money
from . import azure_invoice as az, native_cost as cur

VERSION = "service-labels-1"
# Published billing dimensions and synthetic label profiles in docs/full-bill.md.
DIRECT = {"Azure": {"Azure OpenAI"}, "AWS": {"AmazonBedrock"}}
INFRA = {"Azure": {"Storage", "Virtual Machines"}, "AWS": {"AmazonS3", "AmazonEC2"}}


def classification(provider, label, kind):
    if kind != "Usage":
        return "exception"
    if label in DIRECT[provider]:
        return "ai"
    if label in INFRA[provider]:
        return "other"
    return "unknown"


def charge(value, kind):
    if value.startswith("-"):
        check(kind in {"Credit", "Refund", "Discount", "BundledDiscount"},
              "Negative usage needs separate adjustment evidence.")
        return -money(value[1:])
    amount = money(value)
    check(not amount or kind not in {"Credit", "Refund", "Discount", "BundledDiscount"},
          "Check the sign of this credit against the original.")
    return amount


def label(value):
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 &()._/-]{0,99}", value) and value == value.strip()
          and value.lower() not in {"unknown", "null", "none", "n/a"}, "Check the service identifier.")
    return value


def azure(r, n):
    a, b, when = (az.day(r[k]) for k in ("billingperiodstartdate", "billingperiodenddate", "date"))
    az.calendar(a, b)
    check(a <= when <= b, "The date falls outside this billing month.")
    check(r["billingcurrency"] == r.get("pricingcurrency", "USD") == "USD", "Keep currencies separate.")
    sub, meter, ref, payer, profile = (az.identifier(r[k]) for k in
        ("subscriptionid", "meterid", "invoiceid", "billingaccountid", "billingprofileid"))
    resource = r.get("resourceid", "")
    if resource:
        arm = re.fullmatch(r"/subscriptions/([^/]+)/[^\s]{1,850}", resource, re.I)
        check(arm and arm[1].lower() == sub.lower() and resource.lower().count("/subscriptions/") == 1,
              "Check resource and subscription identity.")
    service = label(r["metercategory"])
    if r["chargetype"] == "Usage" and r.get("quantity"):
        money(r["quantity"])
    if service in DIRECT["Azure"]:
        names = re.findall(r"/providers/(microsoft\.[^/]+)", resource.lower())
        if r.get("consumedservice"):
            names.append(r["consumedservice"].lower())
        check(all(name == "microsoft.cognitiveservices" for name in names),
              "Service identifiers conflict with the Azure OpenAI meter. Verify the resource and consumed service.")
    check(r.get("provider", "Azure") == "Azure" and r["publishertype"] in ("Microsoft", "Marketplace"),
          "Check publisher and provider. Use an Azure export.")
    check(r["chargetype"] in ("Usage", "Purchase", "Refund"), "Unknown charge type. Check the original report.")
    kind = r["chargetype"]
    cost = charge(r["costinbillingcurrency"], kind)
    check(all(charge(r[k], kind) == cost for k in ("costinpricingcurrency", "costinusd") if k in r)
          and money(r.get("exchangeratepricingtobilling", "1")) == money("1"),
          "USD pricing views differ. Check rates and adjustments.")
    if kind == "Usage":
        check(r["pricingmodel"] in ("OnDemand", "Reservation", "Spot", "SavingsPlan", "FlexPlan", "SpotPlus"),
              "Unrecognized pricing model.")
        if r["publishertype"] != "Microsoft":
            kind = "Marketplace"
        elif r["pricingmodel"] != "OnDemand":
            kind = r["pricingmodel"]
        elif any(r.get(k) for k in az.EMPTY) or r.get("frequency", "UsageBased") != "UsageBased":
            kind = "Allocation or terms"
    key = (sub.lower(), str(when), meter.lower())
    return (payer, profile, ref, str(a), str(b), ""), sub, service, meter, when.day, kind, cost, key, resource.lower()


def aws(r, n):
    payer, sub = r["bill/PayerAccountId"], r["lineItem/UsageAccountId"]
    check(all(re.fullmatch("[0-9]{12}", v) for v in (payer, sub)), "Check both AWS accounts.")
    check(r["lineItem/CurrencyCode"] == "USD", "Keep currencies separate.")
    ref = az.identifier(r["bill/InvoiceId"])
    line = az.identifier(r["identity/LineItemId"])
    service = label(r["lineItem/ProductCode"])
    seller = r.get("bill/InvoicingEntity", "")
    check(not seller or seller.isprintable() and len(seller) <= 150, "Check the AWS issuer.")
    check(r.get("bill/BillType", "Anniversary") == "Anniversary", "A separate bill type needs its own review.")
    a, b, x, y = [cur.instant(r[k], n) for k in cur.CUR[3:7]]
    check(a.time() == b.time() == datetime.min.time() and a.day == b.day == 1 and
          2000 <= a.year and 28 <= (b-a).days <= 31 and a <= x < y <= b,
          "Check AWS billing boundaries and the usage interval.")
    kind = r["lineItem/LineItemType"]
    check(kind in ("Usage", "Refund", "Credit", "Fee", "Tax", "Discount", "BundledDiscount",
                   "DiscountedUsage", "RIFee", "SavingsPlanCoveredUsage", "SavingsPlanRecurringFee"),
          "Unsupported AWS posting. Check savings plans and adjustments separately.")
    cost = charge(r["lineItem/UnblendedCost"], kind)
    entity = r.get("bill/BillingEntity", "AWS")
    check(entity in ("AWS", "AWS Marketplace"), "Check AWS billing entity.")
    if kind == "Usage":
        check(not r.get("product/servicecode") or r["product/servicecode"] == service,
              "Product and service codes differ. Verify the original AWS row.")
        if r.get("lineItem/UsageAmount"):
            money(r["lineItem/UsageAmount"])
        check(not r.get("lineItem/TaxType"), "Tax cannot be treated as service usage.")
        check((y-timedelta(microseconds=1)).date() == x.date(), "Usage spans multiple UTC days.")
        if entity != "AWS":
            kind = "Marketplace"
        elif r.get("lineItem/NetUnblendedCost") and money(r["lineItem/NetUnblendedCost"]) != cost:
            kind = "Net rate differs"
    scope = (payer, "", ref, str(a.date()), str((b-timedelta(days=1)).date()), seller)
    return scope, sub, service, line, x.day, kind, cost, line, ""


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
