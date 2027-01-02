"""Reproducible fictional files. No provider credentials or customer data."""
import csv
from datetime import date, timedelta
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2] / "evaluation"


def azure(size=90, month=4, extra=0):
    first = date(2025, month, 1)
    end = first.replace(month=month+1)-timedelta(days=1)
    with (ROOT / "multi95/example/azure.csv").open() as file:
        headers, row = list(csv.reader(file))[:2]
    yield headers + ["ResourceId", "ResourceGroupName", "meterName", "provider"]
    for i in range(size):
        day = i % end.day
        block = i // end.day
        label, amount = [("Azure OpenAI", 5500 if day < 15 else 6500),
                         ("Storage", 200), ("Operations", 100)][block % 3]
        sub = "SUB-16" if block % 3 == 0 else "SUB-42"
        namespace = ("Microsoft.CognitiveServices", "Microsoft.Storage", "Microsoft.Example")[block % 3]
        path = f"/subscriptions/{sub}/resourceGroups/cloud/providers/{namespace}/resources/{UUID(int=block+1)}"
        yield [f"G9500{month:02d}25", row[1], row[2], str(first), str(end), str(first+timedelta(days=day)),
               sub, f"METER-{block%3+4}", label, "Microsoft", "Usage", "USD", "OnDemand",
               str(amount+(extra if not i else 0)) if size < 1000 else f"{i%67}.{i%100:02d}", path,
               "cloud", "Fictional units", "Azure"]


def aws():
    with (ROOT / "invoice94/example/cost.csv").open() as file:
        reader = csv.reader(file)
        yield next(reader)
        for i, row in enumerate(reader):
            yield row
            for name, rate in (("AmazonS3", "60"), ("ExampleService", "20")):
                copy = row[:]
                copy[0], copy[5], copy[10] = f"{name}-{i}", name, rate
                yield copy


def write(path, rows):
    with path.open("w", newline="") as out:
        csv.writer(out, lineterminator="\n").writerows(rows)


if __name__ == "__main__":
    root = ROOT / "full96/example"
    root.mkdir(exist_ok=True)
    write(root / "azure-full.csv", azure())
    write(root / "aws-full.csv", aws())
    write(root / "may.csv", azure(93, 5))
    write(root / "corrected.csv", azure(extra=100))
