"""Monthly, single-payer AWS Data Exports. No file is fetched from manifest URIs."""
from calendar import monthrange
from datetime import date
import re

from evidence.ingest import check
from .azure_invoice import identifier
from .delivery_files import MAX_PARTS, safe

# A named Data Exports projection, with financial dimensions kept separate.
# Always check native headings, including order, before mapping the columns.
REQUIRED = {
    "identity_line_item_id": "identity/LineItemId",
    "bill_payer_account_id": "bill/PayerAccountId",
    "bill_billing_period_start_date": "bill/BillingPeriodStartDate",
    "bill_billing_period_end_date": "bill/BillingPeriodEndDate",
    "bill_invoice_id": "bill/InvoiceId",
    "bill_billing_entity": "bill/BillingEntity",
    "bill_invoicing_entity": "bill/InvoicingEntity",
    "bill_bill_type": "bill/BillType",
    "line_item_usage_account_id": "lineItem/UsageAccountId",
    "line_item_product_code": "lineItem/ProductCode",
    "line_item_line_item_type": "lineItem/LineItemType",
    "line_item_usage_start_date": "lineItem/UsageStartDate",
    "line_item_usage_end_date": "lineItem/UsageEndDate",
    "line_item_currency_code": "lineItem/CurrencyCode",
    "line_item_unblended_cost": "lineItem/UnblendedCost",
}
OPTIONAL = {
    "identity_time_interval": "identity/TimeInterval",
    "line_item_resource_id": "lineItem/ResourceId",
    "line_item_net_unblended_cost": "lineItem/NetUnblendedCost",
    "line_item_usage_amount": "lineItem/UsageAmount",
    "line_item_usage_type": "lineItem/UsageType",
    "line_item_operation": "lineItem/Operation",
    "line_item_tax_type": "lineItem/TaxType",
    "line_item_line_item_description": "lineItem/LineItemDescription",
    "line_item_availability_zone": "lineItem/AvailabilityZone",
}
FIELDS = REQUIRED | OPTIONAL
BAD = "Check the AWS Data Exports manifest, execution ID, schema and row count."
FILES = "Choose all GZIP CSV files in one monthly CUR 2.0 partition from a single export execution."


def _columns(columns):
    check(isinstance(columns, list) and 1 <= len(columns) <= 256, BAD)
    names = []
    for i, item in enumerate(columns, 1):
        check(isinstance(item, dict) and item.keys() == {"name", "type"}, BAD)
        key, kind = item["name"], item["type"]
        check(isinstance(key, str) and key in FIELDS and key not in names,
              f"Unknown or repeated CUR 2.0 column at position {i}. Use the documented Data Exports projection.")
        expected = ("timestamp" if key.endswith("_date") else
                    "double" if key.endswith(("_cost", "_amount")) else "string")
        check(kind == expected, f"Expected {expected} for {key} in the CUR 2.0 manifest.")
        names.append(key)
    missing = sorted(REQUIRED.keys() - set(names))
    check(not missing, "Missing CUR 2.0 columns · " + ", ".join(missing) + ". Request the full cost projection.")
    return names


def manifest(obj):
    check(isinstance(obj, dict) and obj.keys() == {
        "executionId", "exportArn", "columns", "dataFiles", "additionalOutputFiles", "additionalInfo"
    } and obj["additionalOutputFiles"] == [], BAD)
    execution = identifier(obj["executionId"])
    account = re.fullmatch(r"arn:aws:bcm-data-exports:[a-z0-9-]+:([0-9]{12}):export/[A-Za-z0-9._-]+",
                           obj["exportArn"])
    info = obj["additionalInfo"]
    check(account and isinstance(info, dict) and info.keys() == {"rowCount"}
          and type(info["rowCount"]) is int and info["rowCount"] > 0, BAD)
    columns = _columns(obj["columns"])
    paths = obj["dataFiles"]
    check(isinstance(paths, list) and 1 <= len(paths) <= MAX_PARTS, FILES)
    items, numbers = [], set()
    for uri in paths:
        check(isinstance(uri, str) and uri.startswith("s3://"), FILES)
        path = uri[5:]
        name = safe(path)
        pieces = path.split("/")
        check(len(pieces) >= 5 and re.fullmatch("[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", pieces[0]), FILES)
        folders = pieces[:-1]
        if not folders[-1].startswith("BILLING_PERIOD="):
            check(len(folders) >= 5 and re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-" + re.escape(execution), folders[-1]),
                  "The AWS report folder and execution ID differ. Select files from the same run.")
            folders.pop()
        export, folder, partition = folders[-3:]
        match = re.fullmatch(r"BILLING_PERIOD=([0-9]{4})-([0-9]{2})", partition)
        part = re.fullmatch(re.escape(export) + r"-([0-9]{1,8})[.]csv[.]gz", name)
        check(folder == "data" and match and part and int(part[1]) not in numbers, FILES)
        numbers.add(int(part[1]))
        items.append((path, None, None))
    # The common manifest reader checks a single complete parent path for all files.
    start = date(int(match[1]), int(match[2]), 1)
    end = start.replace(day=monthrange(start.year, start.month)[1])
    return dict(provider="AWS", payer=account[1], profile=None, run=execution, columns=columns,
                start=str(start), end=str(end), mode="GZIP", format="CUR 2.0", rows=info["rowCount"]), items


def decode(row, number):
    """Run the existing AWS accounting checks on a manifest-verified native row."""
    from . import native_cost, service_rules
    identity, account, service, line, day, kind, value, key, _ = service_rules.aws(row, number)
    check(identity[-1].strip() and identity[-1].lower() not in {"unknown", "none", "pending", "n/a", "null"},
          "Request the original CUR 2.0 invoicing entity.")
    if "identity/TimeInterval" in row:
        interval = row["identity/TimeInterval"].split("/")
        check(len(interval) == 2, "Check the identity time interval on the original row.")
        begins, ends = (native_cost.instant(token, number) for token in interval)
        check(begins <= native_cost.instant(row["lineItem/UsageStartDate"], number)
              and ends >= native_cost.instant(row["lineItem/UsageEndDate"], number),
              "The usage window differs from the identity interval.")
    resource = row.get("lineItem/ResourceId", "")
    check(not resource or (len(resource) <= 1024 and resource.isprintable() and resource == resource.strip()),
          "Check the AWS resource reference on this row.")
    return identity, account, service, line, day, kind, value, key, resource
