"""Opt-in pinned Microsoft specimens, never customer documents or test credentials."""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.request import urlopen

from enterprise import delivery

PIN = "f3328ba4b7b3e2505b050e1105b79aac780fe55b902a7520751b5132cba6d4f8"
URL = ("https://raw.githubusercontent.com/Azure/azure-rest-api-specs/"
       "699b1cecd72ba8c3fb61586603b1225b0abfcb20/specification/billing/resource-manager/"
       "Microsoft.Billing/Billing/stable/2024-04-01/examples/invoicesGetByBillingAccount.json")


def check(directory):
    directory.mkdir(exist_ok=True)
    path = directory / "azure-original.json"
    raw = path.read_bytes() if path.exists() else urlopen(URL, timeout=20).read(4000)
    assert sha256(raw).hexdigest() == PIN
    if not path.exists():
        path.write_bytes(raw)
    # The wrapper is the actual specimen. Also try its body as a labelled derivative.
    body = json.loads(raw)["responses"]["200"]["body"]
    p = json.loads(raw, parse_float=Decimal)["responses"]["200"]["body"]["properties"]
    values = [p[k]["value"] for k in ("subTotal", "taxAmount", "totalAmount", "amountDue")]
    assert values == [Decimal("33.99"), 1, Decimal("7.53"), Decimal("8.53")]
    assert values[0] + values[1] != values[2] and "rebillDetails" in p
    print(len(raw), PIN, body["name"], *values)
    for name, sample in (("original", raw), ("reserialized body", json.dumps(body).encode())):
        try:
            delivery.control(sample, "Azure")
        except ValueError as exc:
            print(name, "held", str(exc))
        else:
            raise AssertionError("The partial rebill must remain unpaired")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
