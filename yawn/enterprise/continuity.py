"""Run the prior release, fail an upgrade and recover only synthetic, disposable data."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
from time import monotonic, sleep

from .recovery import CUSTODY, pg, require

BASE = "0f7978bf4c41d596b10d9abacc03af240a43ff80"
REPO = Path(__file__).resolve().parents[2]
STATE = Path("private/enterprise")
RUNTIME = [sys.executable, "-m", "enterprise.runtime"]
SETUP = ["bash", "enterprise/local.sh", "setup"]
PROBE = ("import django,sys; django.setup(); "
         "from enterprise.continuity_cases import run; run(*sys.argv[1:])")


def archive(root, revision):
    root.mkdir()
    with tempfile.TemporaryFile() as handle:
        subprocess.run(["git", "archive", "--format=tar", revision], cwd=REPO, stdout=handle, check=True)
        handle.seek(0)
        subprocess.run(["tar", "-xf", "-", "-C", root], stdin=handle, check=True)


def run(cwd, env, *command, allowed=(0,)):
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, timeout=120)
    require(result.returncode in allowed, "Unexpected exit in disposable " + cwd.name + " exercise")
    return result.stdout.decode().strip()


def sql(root, query):
    sock = (root / STATE / "socket").read_text().strip()
    return pg(sock, "psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-d", "spend", "-c", query)


def compare_source(root):
    """Compare complete table contents without emitting identifiers, figures or hashes."""
    tables = ["auth_user", "django_session"] + ["enterprise_" + name for name in (
        "workspace", "membership", "managedidentity", "directorywatermark", "budgetwatch",
        "budgetevent", "costreview", "briefissue", "closeevent", "reviewcase", "caseevent",
        "caseresponse", "audit", "revision")]
    return {t: hashlib.sha256(sql(root, f"SELECT row_to_json(r)::text FROM {t} r ORDER BY 1")).digest()
            for t in tables}


def stop(root, env):
    directory = root / STATE / "db"
    if (directory / "postmaster.pid").exists():
        run(root, env, "pg_ctl", "-D", directory, "-m", "fast", "-w", "stop")


def start(root, env):
    state = root / STATE
    sock = (state / "socket").read_text().strip()
    run(root, env, "pg_ctl", "-D", state / "db", "-l", state / "postgres.log",
        "-o", f"-k {sock} -h '' -p 5432 -c log_min_error_statement=panic -c log_min_messages=panic", "-w", "start")


def switch(source, target, env):
    stop(source, env)
    (source / "private").rename(target / "private")
    start(target, env)


@contextmanager
def service(root, env, action):
    child = subprocess.Popen([*RUNTIME, action], cwd=root, env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        yield child
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=10)


def observe(root, env, name, condition, report):
    until = monotonic() + 25
    while monotonic() < until:
        sample = json.loads(run(root, env, *RUNTIME, "overview", allowed=(0, 1, 2)))
        if sample.get("event") == "operator_overview" and condition(sample):
            report(name, sample)
            return
        sleep(0.2)
    raise RuntimeError("Missing operational evidence for " + name)


def fault_cycle(root, env, report):
    def case(action):
        return json.loads(run(root, dict(env, DJANGO_SETTINGS_MODULE="enterprise.settings"),
                              sys.executable, "-c", PROBE, action))

    report("duplicate", case("interrupt"))
    with service(root, env, "web"):
        observe(root, env, "stopped", lambda s: s["checks"]["web_live"] and not s["checks"]["worker"]
                and not s["checks"]["web_ready"] and s["verdict"] == "stop"
                and "inspect_import_backlog" in s["operations"]["signals"], report)
        stop(root, env)
        observe(root, env, "outage", lambda s: s["checks"]["web_live"] and not s["checks"]["database"]
                and not s["checks"]["web_ready"] and s["verdict"] == "stop", report)
    start(root, env)
    with service(root, env, "web") as web, service(root, env, "worker") as worker:
        observe(root, env, "active", lambda s: all(s["checks"].values()) and s["verdict"] != "stop"
                and s["operations"]["imports"]["oldest_incomplete_seconds"] == 0, report)
        require(web.poll() is None and worker.poll() is None, "Restart failed")
        report("replayed", case("accept"))


def upgrade(old, new, env, report):
    # The old checkout provisions real identity, case, close, correction and issue records.
    run(old, env, *SETUP)
    old_env = dict(env, YAWN_DISPOSABLE=str(old))
    previous = json.loads(run(old, old_env, sys.executable, "-m", "enterprise.close_recovery"))
    require(previous["verified_issues"] == 3 and previous["deletion_replay"], "Incomplete old fixture")
    report("previous", previous)
    sql(old, """INSERT INTO enterprise_managedidentity (user_id, issuer, subject)
                SELECT id, 'https://synthetic.example.test', 'fictional-reviewer'
                FROM auth_user WHERE username='analyst@example.test';
                UPDATE auth_user SET is_active=false WHERE username='analyst@example.test'""")
    require(sql(old, """SELECT count(*) FROM enterprise_managedidentity m JOIN auth_user u ON u.id=m.user_id
                        WHERE NOT u.is_active""").strip() == b"1", "Suspension fixture missing")
    baseline = compare_source(old)
    reference = run(old, old_env, sys.executable, "-m", "enterprise.recovery", "snapshot")
    verify = [sys.executable, "-m", "enterprise.recovery", "verify", reference]
    before = json.loads(run(old, old_env, *verify))
    require(before["promoted"] is False, "Unexpected restore")
    # Inject one index name clash as the private cluster operator. No upgrade step
    # can silently mark migration 0024 applied, serve this database or mutate rows.
    switch(old, new, env)
    sql(new, "CREATE INDEX workspace_activity_recent ON enterprise_audit(id)")
    run(new, env, *SETUP, allowed=(1,))
    applied = sql(new, "SELECT count(*) FROM django_migrations WHERE app='enterprise' AND name LIKE '0024%'")
    require(applied.strip() == b"0" and compare_source(new) == baseline, "Failed migration modified the fixture")
    failure = json.loads(run(new, env, *RUNTIME, "check", allowed=(1,)))
    require(failure["event"] == "runtime_refused", "Served a partial upgrade")
    sql(new, "DROP INDEX workspace_activity_recent")
    # The only migration was atomic and failed. Reopen with the prior code and its
    # unchanged schema. Exercise the matched prior archive separately in quarantine.
    switch(new, old, env)
    run(old, old_env, *RUNTIME, "check")
    restored = json.loads(run(old, old_env, *verify))
    require(compare_source(old) == baseline and not restored["promoted"] and
            restored["matched_audit_events"] == before["matched_audit_events"], "Rollback mismatch")
    report("rollback", dict(upgrade_refused=True, prior_code_and_data_verified=True,
                            matched_tables=len(baseline), quarantine_seconds=restored["restore_seconds"]))
    switch(old, new, env)
    started = monotonic()
    run(new, env, *SETUP)
    run(new, env, *RUNTIME, "check")
    duration = monotonic() - started
    require(compare_source(new) == baseline, "Changed account, report, audit or financial record")
    report("upgrade", dict(matched_tables=len(baseline), setup_and_check_seconds=round(duration, 3),
                           suspended_binding_retained=True, issued_copies_preserved=previous["verified_issues"]))


def verify_loss(root, env, report):
    backup = [sys.executable, "-m", "enterprise.backup_set"]
    frozen = json.loads(run(root, env, *backup, "create", "--writers-stopped"))
    check = [*backup, "verify", frozen.pop("generation")]
    proof = json.loads(run(root, env, *check))
    require(frozen["monthly"] == proof["monthly"] and proof["matched_periods"] == 1,
            "Verified generation lost a revision")
    report("generation", dict(frozen, independently_rechecked=True))
    reference = run(root, env, sys.executable, "-m", "enterprise.recovery", "snapshot")
    fault_env = dict(env, DJANGO_SETTINGS_MODULE="enterprise.settings")
    result = run(root, fault_env, sys.executable, "-c", PROBE, "restore", reference)
    obsolete = json.loads(run(root, env, *check, allowed=(1,)))
    require(obsolete["event"] == "backup_refused" and obsolete["reason"] == "RuntimeError",
            "An older checkpoint passed after the ledger changed")
    report("negative", dict(json.loads(result), obsolete_checkpoint_refused=True))
    stop(root, env)
    # Move the whole application state aside. Only the three custody locations
    # and a separately mounted receipt ledger are available to the cold process.
    (root / STATE).rename(root / "private" / "absent")
    fresh = [root.parent / (key + "_new") for key in CUSTODY]
    for path in fresh:
        path.mkdir(mode=0o700)
    isolated = {key: env[key] for key in ("PATH", "YAWN_RECEIPTS_FILE", *CUSTODY)}
    begin = monotonic()
    record = json.loads(run(root, isolated, sys.executable, "-m", "enterprise.cold_recovery",
                            reference, "--rotate-to", *fresh))
    elapsed = monotonic() - begin
    require(not (root / STATE).exists() and record["rotated"] and not record["promoted"]
            and record["deletion_replay"] and record["monthly"]["issued_copies"] == 3
            and record["monthly"]["cost_revisions"] == 6 and record["matched_periods"] == 0
            and elapsed <= 900, "Failed cold recovery contract")
    report("cold", dict(record, both_restores_seconds=round(elapsed, 3)))


def exercise(folder, evidence_dir):
    old, new = folder / "prior", folder / "candidate"
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    # Both releases must run from the directory containing enterprise/.
    # The pinned baseline predates the move into yawn/.
    archive(old, BASE)
    archive(new, f"{head}:yawn")
    (folder / ".continuity").write_text(str(new))

    def report(name, data):
        print(json.dumps(dict(step=name, evidence=data)), flush=True)
        if evidence_dir:
            with (evidence_dir / (name + ".json")).open("x") as file:
                json.dump(data, file, indent=2)

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        env = dict(PATH=os.environ["PATH"], LC_ALL="C", YAWN_WEB_PORT=str(sock.getsockname()[1]))
    report("source", dict(previous=BASE, candidate=head))
    try:
        upgrade(old, new, env, report)
        ledger = folder / "ledger"
        ledger.mkdir(mode=0o700)
        receipt = (new / STATE / "deletions.sqlite3").rename(ledger / "receipts")
        env.update(YAWN_DISPOSABLE=str(new), YAWN_RECEIPTS_FILE=str(receipt))
        env.update({key: str(new / "private" / key) for key in CUSTODY})
        fault_cycle(new, env, report)
        verify_loss(new, env, report)
    finally:
        for root in (old, new):
            stop(root, env)
            for state in (root / STATE, root / "private/absent"):
                if (state / "socket").is_file():
                    Path((state / "socket").read_text().strip()).rmdir()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, help="New private directory for aggregate results")
    args = parser.parse_args()
    if args.evidence_dir:
        args.evidence_dir.mkdir(mode=0o700)
    folder = Path(tempfile.mkdtemp(prefix="yawn-upgrade-")).resolve()
    try:
        exercise(folder, args.evidence_dir)
    finally:
        # Never remove the working directory of a cluster that failed to stop.
        if not any(folder.rglob("postmaster.pid")):
            shutil.rmtree(folder)


if __name__ == "__main__":
    main()
