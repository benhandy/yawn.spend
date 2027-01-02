"""Opt-in, immutable Microsoft API examples. No account or private file input."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.request import urlopen

from enterprise.delivery import control
from evaluation.review98.originals import PIN, URL

PINS = {
    "invoicesGetByBillingAccount.json": PIN,
    "invoicesGet.json": "4e07e8dca570988ae51c41bccd42b5929670686219731048c8499ae8d423bb00",
    "invoicesGetByBillingSubscription.json": "cdf9eb62526a2a5368b97809a52441286c359131f2c901a2f37d6e98c842daba",
    "invoicesListByBillingAccount.json": "ec4397de2e22952851646433a86ec29af119c0d5899b74a0c9ff749ef72a03ae",
    "invoicesListByBillingProfile.json": "8871ea6cf1830e115cd5e62f111f961e8978cc009fb9408eb4a59a1b51225e78",
    "invoicesListByBillingSubscription.json": "aef3986600102b6b2808177a46c22606e81356c4dbfcbd2793a9006ec3038749",
}


def verify(directory):
    directory.mkdir(exist_ok=True)
    for name, digest in PINS.items():
        path = directory / ("azure-original.json" if digest == PIN else name)
        if path.exists():
            raw = path.read_bytes()
        else:
            with urlopen(URL.rsplit("/", 1)[0] + "/" + name, timeout=20) as stream:
                raw = stream.read(200_001)
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Unexpected Microsoft specimen bytes for " + name)
        if not path.exists():
            path.write_bytes(raw)
        print(name, len(raw), digest)
        body = json.loads(raw)["responses"]["200"]["body"]
        for record in body.get("value", [body]):
            p = record["properties"]
            print(record["name"], p.get("invoicePeriodStartDate"), p.get("invoicePeriodEndDate"),
                  p.get("subTotal"), p.get("taxAmount"), p.get("totalAmount"))
        for label, sample in (("original wrapper", raw), ("reserialized body", json.dumps(body).encode())):
            try:
                control(sample, "Azure")
            except ValueError as exc:
                print(label, "held", exc)
            else:
                raise AssertionError("Partial rebills and multiple invoices must remain held")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
