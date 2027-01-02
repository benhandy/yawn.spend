"""Build fictional download families from the independently controlled April reviews."""
import csv
import io
import json
from pathlib import Path

from evaluation.full96.samples import ROOT
from .panel import archive, gz


def delivery(corrected=False):
    name = "corrected.csv" if corrected else "azure-full.csv"
    raw = (ROOT / "full96/example" / name).read_bytes()
    header, *rows = raw.splitlines(keepends=True)
    root = "exports/cedar/20250401-20250430/"
    run = "a8abcdea-6264-4ee4-937a-0760aa41adac"
    if corrected:
        run = run[:-1] + "e"
    blobs = []
    files = {}
    for i in range(3):
        name = f"part{i}.csv.gz"
        files[name] = gz(header + b"".join(rows[i*30:i*30+30]))
        blobs.append(dict(blobName=root+run+"/"+name, byteCount=len(files[name]), dataRowCount=30))
    manifest = dict(manifestVersion="2024-04-01", byteCount=sum(map(len, files.values())),
                    dataRowCount=90, blobCount=3, blobs=blobs,
                    runInfo=dict(runId=run, startDate="2025-04-01T00:00:00Z", endDate="2025-04-30T00:00:00Z"),
                    exportConfig=dict(exportName="cedar", type="ActualCost", dataVersion="2023-05-01",
                                      resourceId="/providers/Microsoft.Billing/billingAccounts/CEDAR-427/"
                                                 "providers/Microsoft.CostManagement/exports/cedar"),
                    deliveryConfig=dict(partitionData=True, fileFormat="Csv", compressionMode="Gzip"))
    files["manifest.json"] = json.dumps(manifest, indent=2).encode()
    return files


def cur():
    head, *rows = (ROOT / "full96/example/aws-full.csv").read_bytes().splitlines(keepends=True)
    keys = {}
    for i in range(2):
        name = f"cedar-{i+1:05}.csv"
        keys[name+".zip"] = archive({name: head + b"".join(rows[i::2])})
    fields = next(csv.reader(io.StringIO(head.decode())))
    manifest = dict(reportName="cedar", assemblyId="april25", compression="ZIP", contentType="text/csv",
                    billingPeriod=dict(start="20250401T000000.000Z", end="20250501T000000.000Z"),
                    reportKeys=["cloud/cedar/20250401-20250501/april25/"+k for k in keys],
                    columns=[dict(category=h.split("/")[0], name=h.split("/")[1]) for h in fields])
    keys["cedar-Manifest.json"] = json.dumps(manifest, indent=2).encode()
    return keys


if __name__ == "__main__":
    import sys
    root = Path(sys.argv[1])
    root.mkdir(exist_ok=True)
    for name, raw in (delivery() | cur()).items():
        (root / name).write_bytes(raw)
    (root / "revision").mkdir(exist_ok=True)
    for name, raw in delivery(corrected=True).items():
        (root / "revision" / name).write_bytes(raw)
    for name in ("may", "corrected"):
        (root / (name+".csv.gz")).write_bytes(gz((ROOT / f"full96/example/{name}.csv").read_bytes()))
    (root / "april.zip").write_bytes(archive({"april.csv": (ROOT / "full96/example/aws-full.csv").read_bytes()}))
