"""Compare two isolated Git archives on identical checkpoint streams."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from panel import cases
from score import summarize

LOCK = "8932817237234a11d64428e287d2fed1ed7e369325f3907e85ea3a7e6f50f63d"
BASE = "e133e7953954c123258210e17e78f572a67f877a"
WORKER = Path(__file__).resolve().with_name("worker.py")


def archive(repo, ref, root):
    full = subprocess.check_output(["git", "-C", repo, "rev-parse", "--verify", ref+"^{commit}"],
                                   text=True).strip()
    folder = root/full
    if not folder.exists():
        folder.mkdir()
        with subprocess.Popen(["git", "-C", repo, "archive", full], stdout=subprocess.PIPE) as git:
            subprocess.run(["tar", "-xf", "-", "-C", folder], stdin=git.stdout, check=True)
            assert git.wait() == 0
    return folder


def checkpoints(case):
    start = datetime.fromisoformat(case["policy"]["start"]).replace(tzinfo=timezone.utc)
    rows = []
    for t, hour, count in case["checks"]:
        rows = [[str((start+timedelta(days=i)).date()), value] for i, value in enumerate(case["amounts"][:count])]
        if case["error"]:
            pos, until, value = case["error"]
            if pos < count and t < until:
                rows[pos][1] = value
        yield rows, (start+timedelta(days=t, hours=hour)).isoformat()


def breach(case):
    policy = case["policy"]
    day = datetime.combine(datetime.fromisoformat(policy["start"]).date(), time.min, timezone.utc)
    used = Decimal(0)
    for value in case["amounts"]:
        used += Decimal(value)
        if used > Decimal(policy["limit"]):
            return day.isoformat()
        day += timedelta(days=1)
    return None


def run(paths, flags, batch):
    with ExitStack() as stack:
        workers = {}
        for label, folder in paths.items():
            proc = subprocess.Popen([sys.executable, "-B", WORKER], cwd=folder,
                                    env={"PYTHONPATH": str(folder), "PYTHONNOUSERSITE": "1"},
                                    text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            stack.enter_context(proc)
            stack.callback(proc.stdin.close)
            workers[label] = proc
        output = []
        for case in batch:
            trace = {key: [] for key in workers}
            for i, (rows, at) in enumerate(checkpoints(case)):
                for label, proc in workers.items():
                    policy = case["policy"] | (flags if label == "candidate" else {})
                    print(json.dumps([i == 0, policy, rows, at]), file=proc.stdin, flush=True)
                for label, proc in workers.items():
                    trace[label].append(json.loads(proc.stdout.readline()))
            output.append(dict(case=case, breach=breach(case), **trace))
        return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("candidate")
    parser.add_argument("out", type=Path)
    parser.add_argument("policy", nargs="?", type=json.loads, default={"quiet_repeats": True})
    parser.add_argument("--jobs", type=int, default=min(3, max(1, (os.cpu_count() or 2)//2)))
    args = parser.parse_args()
    raw = b"".join((json.dumps(case, separators=(",", ":"), sort_keys=True)+"\n").encode() for case in cases())
    if sha256(raw).hexdigest() != LOCK:
        raise ValueError("Panel changed")
    panel = [json.loads(line) for line in raw.splitlines()]
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        paths = dict(base=archive(args.repo, BASE, Path(scratch)),
                     candidate=archive(args.repo, args.candidate, Path(scratch)))
        with ThreadPoolExecutor(args.jobs) as pool:
            futures = [pool.submit(run, paths, args.policy, panel[i::args.jobs]) for i in range(args.jobs)]
            results = sorted((item for f in futures for item in f.result()), key=lambda p: p["case"]["id"])
    summary = dict(panel=LOCK, base=BASE, candidate=paths["candidate"].name, policy=args.policy)
    summary.update(summarize(results))
    with (args.out/"pairs.jsonl").open("w") as file:
        for item in results:
            print(json.dumps(item, separators=(",", ":")), file=file)
    (args.out/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(json.dumps(summary["overall"], indent=2))


if __name__ == "__main__":
    main()
