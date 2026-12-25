"""One score per document pair, with every original hold in the denominator."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from decimal import Decimal

from enterprise import invoice_math, native_cost
from . import panel


def run():
    assert sha256(Path(panel.__file__).read_bytes()).hexdigest() == (
        "df6d940c67b96b9b70c3f5b21f9edb844152489e6040a3bffea38449348431ce")
    score = Counter()
    for name, statement, cur, expected in panel.cases():
        try:
            doc = invoice_math.read(statement.encode())
            delta = invoice_math.compare(doc, native_cost.project(cur.encode()))
            result = tuple(map(Decimal, (doc["before"], doc["tax"], doc["total"], delta)))
        except ValueError as exc:
            if expected is None:
                score["held"] += 1
            else:
                print(name, exc)
                score["missed"] += 1
        else:
            if expected and result == tuple(map(Decimal, expected)):
                score["exact"] += 1
            else:
                print(name, result, expected)
                score["incorrect" if expected else "unsafe"] += 1
    print(score)
    assert set(score) == {"held", "exact"}


if __name__ == "__main__":
    run()
