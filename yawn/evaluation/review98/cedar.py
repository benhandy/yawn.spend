"""Cedar's fictional purchasing records. The invoice controls are fixed separately."""
import csv
from io import StringIO
from evaluation.full96.samples import ROOT, azure
from evaluation.files97.examples import delivery
from evaluation.files97.panel import gz


def documents(stage):
    control = (ROOT / "multi95/example/azure.json").read_bytes()
    if stage == "march":
        output = StringIO()
        writer = csv.writer(output)
        for i, row in enumerate(azure(93, 3)):
            if i:
                row[13] = {"Azure OpenAI": "4000", "Storage": "400", "Operations": "100"}[row[8]]
            writer.writerow(row)
        march = (control.replace(b"95000425", b"95000325").replace(b"04-30T", b"03-31T")
                 .replace(b"04-01T", b"03-01T").replace(b"189000", b"139500")
                 .replace(b"15120", b"11160").replace(b"204120", b"150660"))
        return {"march.csv.gz": gz(output.getvalue().encode()), "march.json": march}
    if stage == "april":
        different = (control.replace(b"189000", b"196240").replace(b"15120", b"15699.2")
                     .replace(b"204120", b"211939.2"))
        return {**delivery(), "april.json": different}
    if stage == "may":
        may = (control.replace(b"95000425", b"95000525").replace(b"04-30T", b"05-31T")
               .replace(b"04-01T", b"05-01T").replace(b"189000", b"195800")
               .replace(b"15120", b"15664").replace(b"204120", b"211464"))
        return {"may.csv.gz": gz((ROOT / "full96/example/may.csv").read_bytes()), "may.json": may}
    raise ValueError("Unknown month")
