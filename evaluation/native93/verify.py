"""Score every output including false acceptances against sealed expectations."""
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from enterprise.native_cost import project, returning
from . import panel


def run():
    assert sha256(Path(panel.__file__).read_bytes()).hexdigest() == (
        "0b5431e3166dd981b5fbd10d60c31be0eba077d9ec922f32df1d4033a2e7d8eb")
    scores = Counter()
    reports = {}
    for name, text, wanted in panel.cases():
        try:
            result = project(text.encode())
        except ValueError as exc:
            if wanted is None:
                scores["held"] += 1
            else:
                scores["missed"] += 1
                print(name, exc)
            continue
        reports[name] = result
        if wanted is None:
            scores["unsafe"] += 1
            print(name, "unsafe")
        elif [(d, Decimal(x)) for d, x in result["rows"]] == [(d, Decimal(x)) for d, x in wanted]:
            scores["exact"] += 1
        else:
            print(name, "wrong")
            scores["wrong"] += 1
    for left, right, expected in panel.pair_cases():
        assert returning(reports[left], reports[right]) == expected, (left, right)
        scores["scope"] += 1
    print(scores)
    assert not (scores["unsafe"] or scores["missed"] or scores["wrong"])


if __name__ == "__main__":
    run()
