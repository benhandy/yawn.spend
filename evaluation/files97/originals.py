"""Opt-in publisher fixture check. No credentials, customer files or redistribution."""
import csv
from decimal import Decimal, localcontext
import hashlib
import io
from pathlib import Path
import sys
from urllib.request import urlopen

REV = '3c92cd11be4ae70d58646f7bd84a82f8f89c6cd6'
BASE = f'https://raw.githubusercontent.com/microsoft/finops-toolkit/{REV}/src/powershell/Tests/Unit/assets/'
PINS = {
    "EA_ActualCost_Small.csv": "4d71dc329e4a83df4b62476b59026aed168e745339ed735214d5cab4765929fc",
    "EA_AmortizedCost_Small.csv": "3095a223911d407754e1321b434e2f2c6de1b94531bd43951706817e30f52781",
}


def publisher(directory):
    for name, pin in PINS.items():
        path = directory / name
        raw = path.read_bytes() if path.exists() else urlopen(BASE + name, timeout=20).read(40000)
        assert hashlib.sha256(raw).hexdigest() == pin
        if not path.exists():
            path.write_bytes(raw)
        yield path, raw


def controls(raw):
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    assert all(r['BillingCurrency'] == 'USD' for r in rows)
    with localcontext() as ctx:
        ctx.prec = 64
        return len(rows), sum(Decimal(r['Cost']) for r in rows), len({r['SubscriptionId'] for r in rows})


if __name__ == '__main__':
    from enterprise.full_bill import read
    for path, raw in publisher(Path(sys.argv[1])):
        print(path.name, len(raw), controls(raw))
        try:
            print(read(raw)['total'])
        except ValueError as exc:
            print('Held', exc)
