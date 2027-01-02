"""Optional fictional March variant with an explicit unit and effective price."""
import csv
import gzip
from io import StringIO
from pathlib import Path
import sys

from evaluation.review98.cedar import documents


def example():
    files = documents("march")
    raw = gzip.decompress(files["march.csv.gz"])
    header, *rows = csv.reader(StringIO(raw.decode()))
    out = StringIO()
    writer = csv.writer(out)
    writer.writerow(header + ["Quantity", "UnitOfMeasure", "EffectivePrice"])
    for row in rows:
        values = ["400000", "1K Tokens", "0.01"] if row[8] == "Azure OpenAI" else ["", "", ""]
        writer.writerow(row + values)
    return {"measured.csv": out.getvalue().encode(), "march.json": files["march.json"]}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir(exist_ok=True)
    for name, data in example().items():
        with (root / name).open("xb") as f:
            f.write(data)
