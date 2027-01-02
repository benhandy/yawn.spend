"""Legacy Enterprise Agreement Cost column. A reported observation only.

Actual and amortized layouts overlap. No invoice, cash, AI, or trend inference.
Use a separate integer scale here so no legacy monetary contract changes.
"""
import re

from evidence.ingest import check
from . import azure_invoice as az, service_rules

PROVIDER = "Azure EA"
VERSION = "ea-cost-observation-1"
HEADERS = set("""
BillingAccountId BillingAccountName BillingPeriodStartDate BillingPeriodEndDate BillingProfileId
BillingProfileName AccountOwnerId AccountName SubscriptionId SubscriptionName Date Product PartNumber
MeterId ServiceFamily MeterCategory MeterSubCategory MeterRegion MeterName Quantity EffectivePrice
Cost UnitPrice BillingCurrency ResourceLocation AvailabilityZone ConsumedService ResourceId ResourceName
ServiceInfo1 ServiceInfo2 AdditionalInfo Tags InvoiceSectionId InvoiceSection CostCenter UnitOfMeasure
ResourceGroup ReservationId ReservationName ProductOrderId ProductOrderName OfferId IsAzureCreditEligible
Term PublisherName PlanName ChargeType Frequency PublisherType PayGPrice PricingModel CostAllocationRuleName
benefitId benefitName
""".lower().split())


def value(token):
    check(re.fullmatch(r"(0|[1-9][0-9]{0,14})(?:\.[0-9]{1,28})?", token),
          "Use an original nonnegative EA decimal with up to 28 places.")
    whole, _, fraction = token.partition(".")
    return int(whole + fraction.ljust(28, "0"))


def display(amount):
    whole, fraction = divmod(amount, 10**28)
    return f"{whole}.{fraction:028d}".rstrip("0").rstrip(".")


def decode(row, n):
    start, end, when = (az.day(row[k]) for k in ("billingperiodstartdate", "billingperiodenddate", "date"))
    az.calendar(start, end)
    payer, profile, sub, meter = (az.identifier(row[k]) for k in
                                 ("billingaccountid", "billingprofileid", "subscriptionid", "meterid"))
    check(payer == profile and start <= when <= end and row["billingcurrency"] == "USD"
          and row["publishertype"] == "Azure" and not row["costallocationrulename"],
          "Check EA enrollment, month, USD currency, publisher and allocation.")
    service = service_rules.label(row["metercategory"])
    path = row["resourceid"].lower()
    kind = row["chargetype"]
    model = row["pricingmodel"]
    value(row["quantity"])
    check(model in ("OnDemand", "Reservation", "SavingsPlan") and
          re.fullmatch(r"/[^\s]{1,900}", path), "Check EA pricing and resource details.")
    if kind == "Usage":
        check(row["frequency"] == "UsageBased" and path.startswith(f"/subscriptions/{sub.lower()}/")
              and path.count("/subscriptions/") == 1, "Check EA usage and subscription identity.")
        if model != "OnDemand":
            kind = model
        elif any(row[k] for k in ("benefitid", "benefitname", "term", "reservationid",
                                   "reservationname", "productorderid", "productordername")):
            kind = "Additional terms"
    else:
        check(kind == "Purchase" and model == "Reservation" and row["frequency"] == "Recurring"
              and path.startswith("/providers/microsoft.capacity/") and "/subscriptions/" not in path,
              "Only recurring EA reservation purchases and supported usage are recognized.")
    scope = (payer, profile, "", str(start), str(end), "")
    key = (sub.lower(), str(when), meter.lower())
    return scope, sub, service, meter, when.day, kind, value(row["cost"]), key, path


def classify(service, kind):
    if kind != "Usage":
        return "exception"
    return "other" if service in service_rules.INFRA["Azure"] else "unknown"
