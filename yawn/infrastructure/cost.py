"""Planning in whole USD per month, independent of financial calculations. See docs/research/launch.md."""
import csv
import sys

# Environment, active users, app, worker, database, copies, mail, monitoring, extra DB reserve.
BASE = [
    ("local", 0, 0, 0, 0, 0, 0, 0, 0),
    ("test", 5, 10, 10, 15, 5, 0, 0, 0),
    ("ten", 10, 10, 10, 60, 5, 20, 10, 0),
    ("hundred", 100, 25, 25, 60, 5, 20, 20, 0),
    ("thousand", 1000, 50, 50, 120, 5, 30, 50, 30),
    ("ten thousand", 10000, 200, 200, 360, 25, 100, 150, 300),
]


def rows():
    for name, active, web, worker, db, storage, mail, alerts, extra in BASE:
        for mode, workload in (("light", 1), ("expected", 4), ("burst", 16)):
            jobs = active * workload
            peak = (active * workload + 199) // 200
            # Assume 5 MiB per viewing. Round up static site overage to whole USD.
            views = jobs * 10
            network = max(0, (views * 5 - 1024 + 51199) // 51200)
            scale = 2 if mode == "burst" else 1
            compute = 1 if mode == "light" and active >= 1000 else 2 * scale
            costs = (web * compute // 2, worker * compute // 2, db * scale,
                     storage * scale, mail * scale, alerts * scale, extra * scale, network)
            yield (name, mode, active * 3, active, peak, jobs, *costs, sum(costs))


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("environment scenario registered active peak jobs web worker postgres "
                    "backup mail monitoring dbReserve transfer total".split())
    writer.writerows(rows())
