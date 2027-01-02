from io import BytesIO
from pathlib import Path
import json
from fixtures import cases
from enterprise.full_bill import stream
from enterprise.full_history import compare_invoice
from decimal import Decimal

def read(files):
    header = json.dumps([[k,len(v)] for k,v in files.items()]).encode()
    return stream(BytesIO(b"YAWN-FILES-1\n" + header + b"\n" + b"".join(files.values())),local=True)

def classify(files):
    report = read(files)
    if "control" not in report:
        return "report_only", report["total"]
    diff = Decimal(compare_invoice(report, report["control"]))
    return ("comparable_disagreement" if diff else "agreement"), (report["total"], str(diff))

if __name__ == "__main__":
    expected = json.loads(Path(__file__).with_name("expected.json").read_text())
    for key, files in cases():
        try:
            status, detail = classify(files)
        except ValueError as exc:
            status, detail = "invalid_selection", str(exc)
        print("PASS" if status==expected[key] else "DIFF", key, status, detail)
