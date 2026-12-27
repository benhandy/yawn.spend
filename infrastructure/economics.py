"""Monthly USD scenarios. Fixed envelopes are planning assumptions, not quotes."""
import csv
from decimal import Decimal, ROUND_CEILING
import sys

# Businesses, web, worker, primary, extra web + standby, private backup, logs, monitoring, edge reserve
CAPACITY = [
    ("private development", 0, 0, 0, 0, 0, 0, 0, 0, 0),
    ("controlled staging", 2, 10, 10, 15, 0, 5, 5, 5, 10),
    ("pilot", 10, 12, 10, 30, 42, 5, 10, 10, 15),
    ("limited", 100, 25, 25, 30, 55, 5, 20, 15, 30),
    ("growth", 1000, 50, 50, 60, 110, 10, 50, 30, 65),
    ("scale", 10000, 200, 200, 240, 440, 50, 200, 100, 200),
]
COLUMNS = ("profile businesses identities snapshots web worker primary redundancy archive logs monitoring "
           "security pgStorage identity email transfer total").split()


def ceil(amount):
    return int(amount.to_integral_value(rounding=ROUND_CEILING))


def costs():
    for name, businesses, web, worker, primary, ha, backup, logs, monitor, edge in CAPACITY:
        active = businesses * 3
        snapshots = businesses * 60
        # Budget 64 MiB per business for the active series. This is incremental
        # storage planning, even where the database bundle includes space.
        storage = ceil(Decimal(businesses) * 64 / 1024 * Decimal(".215"))
        identity = ceil(Decimal(max(0, active - 10000)) * Decimal(".015"))
        email = 0 if businesses <= 2 else ceil(Decimal(businesses * 30) * Decimal(".0001"))
        transfer = ceil(Decimal(businesses) / 2 * Decimal(".02"))
        amounts = [web, worker, primary, ha, backup, logs, monitor, edge, storage, identity, email, transfer]
        yield [name, businesses, active, snapshots, *amounts, sum(amounts)]


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(costs())
