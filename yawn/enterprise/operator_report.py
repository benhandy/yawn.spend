"""Render up to 24 operator-only diagnostic snapshots offline. No web endpoint."""
import argparse
import base64
from datetime import datetime, timedelta
from html import escape
import json
from pathlib import Path
import sys

from .operator_actions import actions, REVIEW, storage_alerts

ROOT = Path(__file__).resolve().parents[1]
CHECKS = dict(database="Database", runtime_role="Database role", row_policies="Row access policies",
              migrations="Schema", deletion_ledger="Deletion ledger", web_live="Web process",
              web_ready="Service readiness", imports_enabled="Intake enabled", worker="Worker heartbeat")
IDENTITY = dict(local_accounts="Local accounts", fixture_reachable="Test issuer reachable",
                fixture_unavailable="Test issuer unavailable")
TITLES = dict(stop="Keep traffic offline.", review="Review the signals.", clear="Local checks passed.")
EXTRA = {"check_worker_lease", "reconcile_deletion_receipts_offline", "keep_service_offline"}


def require(ok):
    if not ok:
        raise ValueError("Unrecognized or inconsistent diagnostic snapshot")


def amount(number, suffix=""):
    if number is None:
        return "Unknown"
    require(type(number) is int and 0 <= number < 10**15)
    return f"{number:,}{suffix}"


def age(value):
    if type(value) is int and value < 0:
        return "Future timestamp"
    return amount(value, " s")


def unique(pairs):
    require(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def read(path):
    with path.open("rb") as stream:
        data = stream.read(100001)
    require(len(data) <= 100000)
    item = json.loads(data, object_pairs_hook=unique)
    require(item["event"] == "operator_overview" and item["hosting_enabled"] is False)
    when = datetime.fromisoformat(item["captured_utc"])
    require(when.utcoffset() == timedelta(0))
    checks, db, ops = item["checks"], item["database"], item["operations"]
    require(set(checks) == set(CHECKS) and all(type(x) is bool for x in checks.values()))
    require(item["identity"] in IDENTITY and db["support"] in ("ended", "listed", "unverified"))
    require(all(k in REVIEW or k in EXTRA for k in ops["signals"]))
    require(item["recovery"]["age_limit_seconds"] == 900)
    for signal in storage_alerts(ops["local_storage"], 900):
        require(signal in ops["signals"])
    if ops["imports"] is not None and ops["imports"]["oldest_incomplete_seconds"] > 60:
        require("inspect_import_backlog" in ops["signals"])
    if ops["imports"] is None and all(checks.values()):
        require("queue_probe_unavailable" in ops["signals"])
    todo = actions(checks, item["identity"], db, ops["signals"])
    require(todo == item["actions"] and item["verdict"] == (todo[0]["severity"] if todo else "clear"))
    require(item["recovery"]["status"] == "unverified")
    return when, item


def section(number, when, item):
    verdict, checks = item["verdict"], item["checks"]
    db = item["database"]
    ops = item["operations"]
    disk, jobs = ops["local_storage"], ops["imports"]
    steps = [escape(action["instruction"]) for action in item["actions"]]
    if not steps:
        steps = ["Check backup custody and recovery evidence separately before any release."]
    tests = "".join(f'<li>{label}<b class="{"ok" if checks[k] else "bad"}">'
                    f'{"Passed" if checks[k] else "Unconfirmed"}</b></li>' for k, label in CHECKS.items())
    queue = "Unavailable"
    if jobs is not None:
        queue = (amount(jobs["queued"]) + " queued · " + amount(jobs["running"]) + " running · " +
                 amount(jobs["held"]) + " held · " + amount(jobs["failed"]) + " failed")
    readings = [
        ("Import queue", queue),
        ("Oldest incomplete", amount(jobs["oldest_incomplete_seconds"] if jobs else None, " s")),
        ("PostgreSQL major", amount(db["major"]) + " · " + {"listed": "on support calendar",
          "ended": "support ended", "unverified": "support unknown"}[db["support"]]),
        ("Database size", amount(db["size_mib"], " MiB")),
        ("Local free space", amount(disk.get("free_mib"), " MiB")),
        ("Archive file age", age(disk.get("archive_file_age_seconds"))),
        ("Checkpoint file age", age(disk.get("checkpoint_file_age_seconds"))),
        ("Identity", IDENTITY[item["identity"]]),
        ("Probe duration", amount(item["probe_ms"], " ms"))]
    measures = "".join(f"<li>{label}<b>{value}</b></li>" for label, value in readings)
    notes = "".join(f"<p>{text}</p>" for text in steps[1:])
    return f"""<section id="reading-{number}">
      <div class="cap">Snapshot {number} &nbsp; / &nbsp; {when:%d %b %Y · %H:%M:%S} UTC</div>
      <h2>{TITLES[verdict]}</h2>
      <aside><div class="cap">{sum(checks.values())} of {len(checks)} checks confirmed</div>
      <p>{steps[0]}</p></aside>
      <div class="grid"><div><h3>Service checks</h3><ul>{tests}</ul></div>
      <div><h3>At capture</h3><ul>{measures}</ul></div></div>
      {('<h3>Also check</h3>'+notes) if notes else ''}
      <p class="fine">A file timestamp cannot prove a restore. Check the retained generation and replay deletions in quarantine.
      A failed database probe may leave dependent checks unconfirmed. These local counters can miss events.</p>
      <a href="#top">↑ All snapshots</a></section>"""


def render(paths):
    require(1 <= len(paths) <= 24)
    readings = sorted(map(read, paths), key=lambda pair: pair[0], reverse=True)
    links, body = [], []
    for number, (when, item) in enumerate(readings, 1):
        links.append(f'<a href="#reading-{number}">{number:02} · {when:%H:%M:%S} · {item["verdict"].title()} ↓</a>')
        body.append(section(number, when, item))
    template = (ROOT/"enterprise/operator.html").read_text()
    def asset(file):
        return base64.b64encode((ROOT/"web"/file).read_bytes()).decode()
    return (template.replace("%BRAND%", asset("mark.svg")).replace("%TYPE%", asset("inter.woff2"))
            .replace("%LINKS%", "".join(links)).replace("%SECTIONS%", "".join(body)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots", nargs="+", type=Path)
    try:
        print(render(parser.parse_args().snapshots))
    except (OSError, AttributeError, KeyError, ValueError, TypeError, OverflowError, RecursionError):
        sys.exit("Report withheld. Check the local overview files and release version.")
