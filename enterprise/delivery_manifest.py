"""Only explicit manifest members may be assembled into one cost observation."""
from datetime import date, timedelta
import json
import re

from evidence.ingest import check
from . import cur2
from .azure_invoice import identifier
from .delivery_files import MAX_PARTS, safe
from .invoice_math import invalid_number, unique

BAD = "Check the original manifest version, delivery settings and report identifiers."
SCOPE = "Manifest dates, account or report type differ from the charges. Select one original delivery."
MEMBERS = "Select all parts from just one delivery. Keep original names and remove unrelated files."


def fields(value, allowed):
    check(isinstance(value, dict) and value.keys() <= set(allowed.split()), BAD)
    return value


def number(value):
    check(type(value) is int and value > 0, BAD)
    return value


def day(value):
    check(re.fullmatch(r"\d{4}-\d\d-\d\d(?:T00:00:00(?:\.0+)?Z?)?", value), BAD)
    return date.fromisoformat(value[:10])


def azure(obj):
    fields(obj, "manifestVersion byteCount blobCount dataRowCount exportConfig deliveryConfig runInfo blobs")
    check(obj["manifestVersion"] == "2024-04-01", BAD)
    config = fields(obj["exportConfig"], "type resourceId exportName dataVersion apiVersion timeFrame granularity")
    delivery = fields(obj["deliveryConfig"],
                      "fileFormat compressionMode partitionData dataOverwriteBehavior containerUri rootFolderPath")
    run = fields(obj["runInfo"], "executionType submittedTime runId startDate endDate")
    run_id = identifier(run["runId"])
    scope = re.fullmatch(r"/providers/Microsoft\.Billing/billingAccounts/([^/]+)"
                         r"(?:/billingProfiles/([^/]+))?/providers/Microsoft\.CostManagement/exports/([^/]+)",
                         config["resourceId"], re.I)
    check(scope and scope[3] == config["exportName"] and config["type"] == "ActualCost"
          and delivery["fileFormat"].lower() == "csv" and delivery["partitionData"] is True,
          "Choose one Azure ActualCost CSV delivery at billing account or billing profile scope.")
    mode = {"none": "CSV", "gzip": "GZIP"}[delivery["compressionMode"].lower()]
    blobs = obj["blobs"]
    check(isinstance(blobs, list) and number(obj["blobCount"]) == len(blobs) <= MAX_PARTS, BAD)
    start, end = day(run["startDate"]), day(run["endDate"])
    suffix = [config["exportName"], f"{start:%Y%m%d}-{end:%Y%m%d}", run_id]
    items = []
    for blob in blobs:
        fields(blob, "blobName byteCount dataRowCount")
        path = blob["blobName"]
        check(safe(path).lower().endswith(".csv.gz" if mode == "GZIP" else ".csv"), BAD)
        check(path.split("/")[-4:-1] == suffix,
              "The Azure partition folder differs from the export, billing dates or run ID.")
        if "rootFolderPath" in delivery:
            check("/".join(path.split("/")[:-4]) == delivery["rootFolderPath"].strip("/"), BAD)
        items.append((path, number(blob["byteCount"]), number(blob["dataRowCount"])))
    check(sum(v[1] for v in items) == number(obj["byteCount"]) and
          sum(v[2] for v in items) == number(obj["dataRowCount"]), "Azure manifest controls disagree.")
    return dict(provider="Azure", payer=identifier(scope[1]), profile=scope[2], run=run_id,
                start=str(start), end=str(end), mode=mode), items


def instant(value):
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T00:00:00(?:\.0+)?Z", value):
        return day(value)
    check(re.fullmatch(r"[0-9]{8}T000000(?:\.0+)?Z", value), BAD)
    return date.fromisoformat(value[:8])


def aws(obj):
    fields(obj, "assemblyId reportName reportId reportKeys billingPeriod compression contentType "
                "payerAccountId accountId account bucket prefix columns additionalArtifactKeys charset")
    period = fields(obj["billingPeriod"], "start end")
    start, end = instant(period["start"]), instant(period["end"])
    assembly = identifier(obj["assemblyId"])
    name = obj["reportName"]
    check(safe(name) == name and not obj.get("additionalArtifactKeys") and
          obj.get("contentType", "text/csv") == "text/csv" and
          obj.get("charset", "UTF-8").lower() == "utf-8", BAD)
    mode = obj["compression"].upper()
    ext = {"GZIP": ".csv.gz", "ZIP": ".csv.zip"}[mode]
    keys = obj["reportKeys"]
    check(isinstance(keys, list) and 1 <= len(keys) <= MAX_PARTS, BAD)
    for path in keys:
        file = safe(path)
        check(re.fullmatch(re.escape(name) + r"-[0-9]+" + re.escape(ext), file), BAD)
        folder = path.split("/")[:-1]
        month = f"{start:%Y%m%d}-"
        if folder and folder[-1] == assembly:
            folder = folder[:-1]
        check(len(folder) >= 2 and folder[-2] == name, BAD)
        if "prefix" in obj:
            check("/".join(folder[:-2]) == obj["prefix"].strip("/"), BAD)
        interval = folder[-1]
        check(interval in {month+f"{d:%Y%m%d}" for d in (end, end-timedelta(days=1))}, SCOPE)
    accounts = [obj[k] for k in ("payerAccountId", "accountId", "account") if k in obj]
    payer = accounts[0] if accounts else None
    if accounts:
        check(re.fullmatch("[0-9]{12}", payer) and all(k == payer for k in accounts), BAD)
    columns = None
    if "columns" in obj:
        check(isinstance(obj["columns"], list) and 1 <= len(obj["columns"]) <= 256, BAD)
        columns = []
        for column in obj["columns"]:
            fields(column, "category name")
            columns.append(column["category"] + "/" + column["name"])
    return dict(provider="AWS", payer=payer, profile=None, run=assembly, columns=columns,
                start=str(start), end=str(end-timedelta(days=1)), mode=mode), [(k, None, None) for k in keys]


def plan(parts):
    supplied = {}
    manifests = []
    for part in parts:
        name = safe(part.name)
        check(name.casefold() not in supplied, "Two files have the same name. Choose one delivery.")
        supplied[name.casefold()] = part
        if name.lower().endswith(".json"):
            manifests.append(part)
    if len(parts) == 1 and not manifests:
        item = parts[0]
        check(not re.fullmatch(r"(?:part[-_]?\d+.*|.+-\d+\.csv\.(?:zip|gz))", item.name, re.I),
              "This looks like a report partition. Include the original manifest and all listed files.")
        lower = item.name.lower()
        if lower.endswith((".gz", ".zip")):
            check(item.encoding() == ("GZIP" if lower.endswith(".gz") else "ZIP"),
                  "Compression differs from the file name. Check the original download.")
        return None, [(item, None)]
    check(len(manifests) == 1, "Choose one manifest JSON with all its original files. No reports were combined.")
    manifest, = manifests
    check(manifest.size <= 1_000_000, "Use one original manifest up to 1 MB.")
    try:
        obj = json.loads(b"".join(manifest.blocks()).decode("utf-8-sig"), object_pairs_hook=unique,
                         parse_constant=invalid_number, parse_float=invalid_number)
        if "dataFiles" in obj or "executionId" in obj:
            meta, items = cur2.manifest(obj)
        else:
            meta, items = azure(obj) if "blobs" in obj else aws(obj)
    except (KeyError, TypeError, AttributeError, IndexError, RecursionError, json.JSONDecodeError, UnicodeError):
        raise ValueError(BAD) from None
    meta.update(digest=manifest.sha(), name=manifest.name, size=manifest.size)
    names = [safe(path) for path, _, _ in items]
    check(len({n.casefold() for n in names}) == len(names) and
          len({path.rpartition("/")[0] for path, _, _ in items}) == 1, MEMBERS)
    files = {p.name: p for p in parts if p is not manifest}
    missing = [n for n in names if n not in files]
    check(files.keys() <= set(names), MEMBERS)
    check(not missing, f"{len(files)} of {len(names)} report files received. "
          f"Missing {', '.join(missing[:3])}. Select the manifest and all parts together.")
    plan = []
    for path, size, rows in items:
        part = files[safe(path)]
        check(part.encoding() == meta["mode"] and (size is None or size == part.size),
              "File size or compression differs from the manifest. Download this delivery again.")
        plan.append((part, rows))
    return meta, plan


def verify(meta, report):
    if meta:
        check(all(meta[k] is None or meta[k] == report[k] for k in ("payer", "profile", "start", "end", "provider")),
              SCOPE)
        if meta.get("format") == "CUR 2.0":
            check(meta["rows"] == report["count"],
                  "The CUR 2.0 manifest row count differs. Check all parts of the same execution.")
