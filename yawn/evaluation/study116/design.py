"""Fictional crossover allocation and expectations. No application imports."""
from decimal import Decimal
import json
from pathlib import Path

from evaluation.workbook82.forms import prepare

ROOT = Path(__file__).resolve().parents[2]
# Keep the same positions on return. Every form is first and second once per method.
ORDER = ("SA YB", "YB SA", "SB YA", "YA SB", "SC YD", "YD SC", "SD YC", "YC SD")
# Independent AWS exercise. The unchanged CUR contains thirty days at 8,000 USD.
# Invoice pretax, 8% tax, total and invoice minus usage. Keep both signs.
INVOICES = {
    "A": (242400, 19392, 261792, 2400),
    "B": (237600, 19008, 256608, -2400),
    "C": (244800, 19584, 264384, 4800),
    "D": (235200, 18816, 254016, -4800),
}


def invoice(form):
    example = ROOT / "evaluation/invoice94/example"
    source = json.loads((example / "invoice.json").read_text())
    pretax, tax, total, _ = INVOICES[form]
    amounts = source["InvoiceSummaries"][0]["BaseCurrencyAmount"]
    amounts["TotalAmountBeforeTax"] = amounts["AmountBreakdown"]["SubTotalAmount"] = f"{pretax}.00"
    amounts["AmountBreakdown"]["Taxes"]["TotalAmount"] = f"{tax}.00"
    amounts["TotalAmount"] = f"{total}.00"
    return {"cost.csv": (example / "cost.csv").read_bytes(),
            "invoice.json": (json.dumps(source, indent=2) + "\n").encode()}


def keys(day):
    """Preserve the locked answers. Add dated source pairs for the blinded scorer."""
    result = prepare(day)
    from evaluation.workbook82.forms import FORMS, aster
    for index, (form, args) in enumerate(FORMS.items()):
        _, books, _ = aster(index, *args[:4])
        data = result[form]["aster"]
        data["pairs"] = [
            [row, a[0], a[2], b[0], b[2], str(Decimal(b[2]) - Decimal(a[2]))]
            for row in data["rows"]
            for a, b in [(books[0][row-2], books[1][row-2])]
        ]
    return result
