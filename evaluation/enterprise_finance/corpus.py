"""Fictional provider-shaped inputs. No application imports, credentials or user files."""
from calendar import monthrange
import csv
import gzip
import io
import json
import re
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1]
# Microsoft MCA cost and usage details, schema 2026-10-01, in published order.
MCA = """
invoiceId previousInvoiceId billingAccountId billingAccountName billingProfileId billingProfileName
invoiceSectionId invoiceSectionName resellerName resellerMpnId costCenter billingPeriodEndDate
billingPeriodStartDate servicePeriodEndDate servicePeriodStartDate date serviceFamily productOrderId
productOrderName consumedService meterId meterName meterCategory meterSubCategory meterRegion ProductId
ProductName SubscriptionId subscriptionName publisherType publisherId publisherName resourceGroupName
ResourceId resourceLocation location effectivePrice quantity unitOfMeasure chargeType billingCurrency
pricingCurrency costInBillingCurrency costInPricingCurrency costInUsd paygCostInBillingCurrency
paygCostInUsd exchangeRatePricingToBilling exchangeRateDate isAzureCreditEligible serviceInfo1
serviceInfo2 additionalInfo tags PayGPrice frequency term reservationId reservationName pricingModel
unitPrice costAllocationRuleName benefitId benefitName provider priceFactors supplementalChargeDetails
""".split()
COMPANIES = {"Mosaic": 11, "Juniper": 22, "Harbor": 33}


def dates(month):
    return [f"2025-{month:02d}-{day:02d}" for day in range(1, monthrange(2025, month)[1] + 1)]


def usd(cents):
    if cents < 0:
        raise ValueError("Expected a positive posting or zero")
    return f"{cents // 100}.{cents % 100:02d}"


def azure(company, month, size, *, correction=0, destination=None):
    """A complete monthly file with three subscriptions and shared resources."""
    calendar = dates(month)
    org = COMPANIES[company]
    meters = (("Azure OpenAI", "Microsoft.CognitiveServices", "Product", "1K Tokens"),
              ("Storage", "Microsoft.Storage", "Operations", "GB"),
              ("Observability", "Microsoft.Insights", "Shared", "Units"))
    buf = io.BytesIO() if destination is None else destination
    with gzip.GzipFile(filename="", fileobj=buf, mode="wb", compresslevel=3, mtime=0) as compressed, \
            io.TextIOWrapper(compressed, encoding="utf-8", newline="") as rows:
        writer = csv.writer(rows, lineterminator="\n")
        writer.writerow(MCA)
        templates = []
        for index, (service, namespace, unit, measure) in enumerate(meters):
            sub = f"SUB-{org}-{index}"
            arm = f"/subscriptions/{sub}/resourceGroups/finance/providers/{namespace}/accounts/"
            values = dict(invoiceId=f"MCA-{org}-{month}", billingAccountId=f"ORG-{org}", billingAccountName=company,
                          billingProfileId=f"BP-{org}", billingProfileName="Central",
                          invoiceSectionId=f"SECTION-{index}", invoiceSectionName=unit,
                          costCenter=f"CC-{index}" if index != 2 else "", billingPeriodStartDate=calendar[0],
                          billingPeriodEndDate=calendar[-1], servicePeriodStartDate=calendar[0],
                          servicePeriodEndDate=calendar[-1], serviceFamily="Cloud", consumedService=namespace,
                          meterId=f"METER-{index}", meterName=measure, meterCategory=service,
                          meterSubCategory="Standard", meterRegion="US East", ProductId=f"P-{index}",
                          ProductName=service, SubscriptionId=sub, subscriptionName=unit,
                          publisherType="Microsoft", publisherName="Microsoft", resourceGroupName="finance",
                          resourceLocation="eastus", location="US East", effectivePrice="0.01",
                          unitOfMeasure=measure, chargeType="Usage", billingCurrency="USD", pricingCurrency="USD",
                          exchangeRatePricingToBilling="1", exchangeRateDate=calendar[0],
                          isAzureCreditEligible="True", tags=json.dumps({"unit": unit}),
                          PayGPrice="0.012", frequency="UsageBased", pricingModel="OnDemand",
                          unitPrice="0.01", provider="Azure")
            templates.append(([values.get(k, "") for k in MCA], arm))
        for i in range(size):
            block, day = divmod(i, len(calendar))
            category = block % 3
            fields, path = templates[category]
            growth = month * 11 if category == 0 else 0
            if company == "Harbor" and category == 1:
                growth -= month * 5
            cents = 100 + i % 6263 + growth + (correction if not i else 0)
            # One cent per usage unit and a separately labelled retail price.
            fields[15] = calendar[day]
            fields[33] = path + f"fictional-{block}"
            fields[37] = str(cents)
            fields[42:45] = [usd(cents)] * 3
            fields[45:47] = [f"{cents * 12 // 1000}.{cents * 12 % 1000:03d}"] * 2
            writer.writerow(fields)
    if destination is None:
        return buf.getvalue()


def azure_invoice(company, month, before):
    """Use the repository's fictional Azure response structure with independent cents."""
    record = json.loads((EXAMPLES / "multi95/example/azure.json").read_bytes())
    org = COMPANIES[company]
    ref = f"MCA-{org}-{month}"
    base = f"/providers/Microsoft.Billing/billingAccounts/ORG-{org}"
    record.update(name=ref, id=base + "/invoices/" + ref)
    calendar = dates(month)
    data = record["properties"]
    data.update(billingProfileId=base + f"/billingProfiles/BP-{org}", invoicePeriodStartDate=calendar[0]+"T00:00:00Z",
                invoicePeriodEndDate=calendar[-1]+"T00:00:00Z")
    tax = (before * 8 + 50) // 100
    for field, amount in [("subTotal", before), ("billedAmount", before), ("taxAmount", tax),
                          ("amountDue", before+tax), ("totalAmount", before+tax)]:
        data[field]["value"] = "$" + usd(amount)
    # JSON numeric tokens directly from integers, with no binary float roundtrip.
    return re.sub(r'"[$]([0-9]+[.][0-9]+)"', r'\1', json.dumps(record)).encode()

CUR2 = """
identity_line_item_id bill_payer_account_id bill_billing_period_start_date bill_billing_period_end_date
bill_invoice_id bill_billing_entity bill_invoicing_entity bill_bill_type line_item_usage_account_id
line_item_product_code line_item_line_item_type line_item_usage_start_date line_item_usage_end_date
line_item_currency_code line_item_unblended_cost line_item_net_unblended_cost line_item_resource_id
""".split()


def aws(month, *, run="run-A", correction=0, gap=60000, hours=1):
    """Harbor Robotics moves compute onto AWS, billed under one fictional payer."""
    calendar = dates(month)
    next_month = dates(month+1)[0] if month < 12 else "2026-01-01"
    payer = "999999999999"
    ref = f"AB-{month:02}"
    issuer = "Amazon Web Services, Inc."
    parts = {}
    before = gap
    count = 0
    for number, (service, hourly) in enumerate((("AmazonBedrock", 400+month*110), ("AmazonEC2", 201)), 1):
        csv_data = io.StringIO()
        writer = csv.writer(csv_data, lineterminator="\n")
        writer.writerow(CUR2)
        for day, tomorrow in zip(calendar, calendar[1:]+[next_month]):
            for hour in range(0, 24, hours):
                count += 1
                amount = hourly * hours + (correction if count == 1 else 0)
                before += amount
                start = f"{day}T{hour:02}:00:00Z"
                stop = f"{day}T{hour+hours:02}:00:00Z" if hour+hours < 24 else tomorrow+"T00:00:00Z"
                writer.writerow([f"item-{count}", payer, calendar[0]+"T00:00:00Z", next_month+"T00:00:00Z",
                                 ref, "AWS", issuer, "Anniversary", payer, service, "Usage", start,
                                 stop, "USD", usd(amount), usd(amount), f"private-resource-{number}"])
        parts[f"harbor-{number:05}.csv.gz"] = gzip.compress(csv_data.getvalue().encode(), mtime=0)
    folder = f"s3://example-fixtures/harbor/data/BILLING_PERIOD=2025-{month:02}"
    manifest = {
        "executionId": run, "exportArn": f"arn:aws:bcm-data-exports:us-east-1:{payer}:export/harbor",
        "columns": [{"name": col, "type": "timestamp" if col.endswith("_date") else
                     "double" if col.endswith("_cost") else "string"} for col in CUR2],
        "dataFiles": [folder+"/"+name for name in parts], "additionalOutputFiles": [],
        "additionalInfo": {"rowCount": count}}
    parts["harbor-Manifest.json"] = json.dumps(manifest).encode()
    tax = (before * 8 + 50) // 100
    doc = json.loads((EXAMPLES / "invoice94/example/invoice.json").read_bytes())
    record = doc["InvoiceSummaries"][0]
    record.update(AccountId=payer, InvoiceId=ref, BillingPeriod={"Year": 2025, "Month": month})
    record["BaseCurrencyAmount"].update(TotalAmountBeforeTax=usd(before), TotalAmount=usd(before+tax),
                                      AmountBreakdown={"SubTotalAmount": usd(before),
                                                       "Taxes": {"TotalAmount": usd(tax)}})
    parts["invoice.json"] = json.dumps(doc).encode()
    return parts
