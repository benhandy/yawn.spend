"""Bounded row indexes for a read-only parser. Never write a scratch ledger."""
from hashlib import sha256
from heapq import merge

# Strip individual Python object overhead after sorting one batch. Hold the
# complete bytes, including duplicates, to reproduce old correction digests.
BATCH = 16_384


def _records(buffer, width):
    for start in range(0, len(buffer), width):
        yield buffer[start:start + width]


class SortedRecords:
    def __init__(self, width):
        self.width = width
        self.batch = []
        self.runs = []

    def append(self, record):
        if len(record) != self.width:
            raise ValueError("Unexpected evidence key length.")
        self.batch.append(record)
        if len(self.batch) == BATCH:
            self._flush()

    def _flush(self):
        self.batch.sort()
        self.runs.append(b"".join(self.batch))
        self.batch.clear()

    def sorted(self):
        if not self.runs:
            self.batch.sort()
            yield from self.batch
        else:
            if self.batch:
                self._flush()
            yield from merge(*(_records(run, self.width) for run in self.runs))
        self.batch.clear()
        self.runs.clear()

    def digest(self):
        control = sha256()
        for record in self.sorted():
            control.update(record)
        return control.hexdigest()


class PostingIds:
    """Fail closed on any repeated key across the entire delivery and all parts."""

    def __init__(self):
        self.keys = SortedRecords(36)
        self.recent = set()

    def add(self, key, number):
        if key in self.recent:
            raise ValueError(f"Possible duplicate at row {number}. Compare the source references.")
        self.keys.append(key + number.to_bytes(4, "big"))
        self.recent.add(key)
        if not self.keys.batch:
            self.recent.clear()

    def verify(self):
        if not self.keys.runs:
            return
        previous = None
        for record in self.keys.sorted():
            if previous and previous[:32] == record[:32]:
                first = int.from_bytes(previous[32:], "big")
                number = int.from_bytes(record[32:], "big")
                raise ValueError(f"Possible duplicate at row {number}. Compare the source references with row {first}.")
            previous = record
