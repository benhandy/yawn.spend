"""Disposable fixture only. Launched by rehearse.sh from an empty tracked checkout."""
import json
import os
from pathlib import Path

from cryptography.fernet import InvalidToken

from .recovery import CUSTODY, Outdated, pg, require, snapshot, verify, vault


def run():
    import django
    os.umask(0o077)
    os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
    django.setup()
    from django.conf import settings
    from django.test import override_settings
    from django.contrib.auth.models import User
    from django.contrib.sessions.backends.db import SessionStore
    from django.http import Http404
    from django.db import connection, transaction
    from datetime import datetime, timezone
    from . import ingest, jobs, retention, watch
    from .watch_input import sample_policy
    from .fixtures import provision
    from .agent_math import ASTER
    from .models import AgentPlan, Membership, Workspace, Invitation, Audit
    from pilot import finance, store
    from pilot.report import render_brief

    require(Path.cwd().resolve() == settings.ROOT and
            os.environ.get("YAWN_DISPOSABLE") == str(settings.ROOT)
            and not Workspace.objects.exists() and not User.objects.exists(),
            "An empty disposable rehearsal checkout is required")
    # Always sandbox the drill, even if an operator has configured their own vault.
    state = settings.STATE
    volume = state.parent / "receipt-volume"
    volume.mkdir(mode=0o700)
    receipt_file = str((state / "deletions.sqlite3").rename(volume / "ledger.sqlite3"))
    settings.RECEIPT_FILE = receipt_file
    for name in CUSTODY:
        location = state.parent / name
        location.mkdir(mode=0o700)
        os.environ[name] = str(location)
    provision((("aster", "Aster Studio"), ("birch", "Birch Works"), ("pine", "Pine Studio"),
               ("elm", "Elm Studio"), ("cedar", "Cedar Studio"), ("fir", "Fir Studio"), ("bay", "Bay Studio")))
    a, b, c, d, cedar, fir, bay = Membership.objects.filter(role="owner").order_by("pk")
    reader = Membership.objects.get(workspace=b.workspace, role="reviewer")
    files = settings.ROOT / "examples/pilot"

    def import_file(owner, index, data, ext):
        request = jobs.enqueue(owner, index, data, ext)
        require(jobs.work_once(), "Worker did not claim the import")
        return jobs.accept(owner, request.pk)

    for owner, name in ((a, "aster"), (b, "birch")):
        for i, ext in enumerate(("csv", "xlsx")):
            import_file(owner, i, (files / f"{name}.{ext}").read_bytes(), ext)
    import_file(d, 0, (files / "aster.csv").read_bytes(), "csv")
    decision_files = settings.ROOT / "evaluation/duplicates"
    import_file(c, 0, (decision_files / "baseline.csv").read_bytes(), "csv")
    original = jobs.enqueue(c, 1, (decision_files / "ambiguous.csv").read_bytes(), "csv")
    require(jobs.work_once(), "Missing held source")
    replacement = jobs.enqueue(c, 1, (decision_files / "consolidated.csv").read_bytes(), "csv",
                               repair=(original.pk, "separate"))
    require(jobs.work_once(), "Missing replacement")
    jobs.accept(c, replacement.pk)
    old = store.history(b)[0]
    prior = snapshot()
    raw = (files / "birch.csv").read_text()
    corrected = raw.replace("125.00", "126.00")
    require(corrected != raw, "Review the correction fixture")
    expected = import_file(b, 2, corrected.encode(), "csv")
    require(expected.version == 2, "Correction not applied")

    def brief(owner=b):
        pair = store.history(owner)[::-1]
        return render_brief(pair, finance.review(*(r.data for r in pair)))

    source_text = brief(c)
    require("two separate charges combined" in source_text and "USD +4.50" in source_text,
            "Source decision control failed")
    text = brief()
    require("241.00" in text and "-31.00" in text, "Independent EUR control failed")
    # Deliberately snapshot with transient records present.
    session = SessionStore()
    session["workspace"] = a.workspace_id
    session.save()
    Invitation.objects.create(workspace=b.workspace, email="pilot@sample.test", token="example")
    jobs.enqueue(a, 2, (files / "aster-third.csv").read_bytes(), "csv")
    with transaction.atomic():
        for owner in (a, b):
            AgentPlan.objects.create(workspace=store._workspace(owner, write=True),
                                     inputs=ASTER, growth=50, example=True)
    instant = datetime(2026, 4, 15, 9, tzinfo=timezone.utc)
    for owner in (a, b):
        watch.change(owner, 0, "save", sample_policy(instant.date()), now=instant)
    monitoring = watch.read(b)
    require(monitoring["active"] and monitoring["notice"], "Missing local warning")
    terms = sample_policy(instant.date()) | {"synthetic": False}
    initial = watch.change(c, 0, "save", terms, now=instant)
    binding = ingest.change(c, initial["version"], 0, "connect",
                            dict(complete="yes", kind="csv", automatic="yes"), now=instant)
    target = Path(binding["path"])
    stage = target.with_suffix(".tmp")
    stage.write_bytes(b"date,scope,unit,amount\n2026-04-01,Northstar / production,USD,5000\n")
    stage.replace(target)
    require(ingest.tick(c, now=instant), "Scheduled source was not processed")
    accepted = watch.read(c)
    require(accepted.get("provenance") and accepted["rows"] == [["2026-04-01", "5000"]],
            "Missing accepted source evidence")
    from . import close_math
    examples = settings.ROOT / "evaluation/close92/example"
    statement = store.save(cedar, 0, finance.parse((examples / "charges.csv").read_bytes(), "csv"))
    config = terms | dict(scope="Cedar / compute", start="2025-04-01", end="2025-04-04")
    opened = watch.change(cedar, 0, "save", config, now=instant)
    pair = close_math.compare((examples / "meter-source.csv").read_text(),
                              (examples / "bill-source.csv").read_text())
    rows = [[r["date"], r["amount"]] for r in pair["usage"]["rows"]]
    closed = watch.change(cedar, opened["version"], "import", dict(rows=rows), now=instant)
    with transaction.atomic():
        store._workspace(cedar, write=True)
        statement.close_check = dict(rule=close_math.RULE, usage=closed["version"], statement=statement.pk,
                                     saved=instant.isoformat(), pair=close_math.bind(pair, closed, statement.data))
        statement.save(update_fields=["close_check"])
    from . import native_cost, parser
    native = settings.ROOT / "evaluation/native93/example"
    report = parser.cost((native / "cur.csv").read_bytes())
    invoice = store.save(fir, 0, parser.parse((native / "statement.csv").read_bytes(), "csv"))
    budget = terms | dict(scope=report["label"], start=report["start"], end=report["end"])
    first = watch.change(fir, 0, "save", budget, now=instant)
    watch.change(fir, first["version"], "import", dict(rows=report["rows"], cost_report=report), now=instant)
    from . import invoice_math, invoice_review
    from .models import BudgetWatch
    files94 = settings.ROOT / "evaluation/invoice94/example"
    original = parser.cost((files94 / "cost.csv").read_bytes())
    doc = parser.invoice((files94 / "invoice.json").read_bytes(), "json")
    setup = watch.change(bay, 0, "save", budget | dict(scope=original["label"]), now=instant)
    watch.change(bay, setup["version"], "import", dict(rows=original["rows"], cost_report=original), now=instant)
    with transaction.atomic():
        bay.workspace = store._workspace(bay, write=True)
        event, notice = invoice_review.source(bay, watch.read(bay), instant)
        row = invoice_review.candidate(doc, event, notice, None, [], instant)
        require(row["delta"] == "+2400", "Monthly invoice did not match")
        invoice_review.persist(bay, BudgetWatch.objects.get(workspace=bay.workspace), [], None,
                               row, dict(confirm="yes"), instant)
        from . import monthly
        files95 = settings.ROOT / "evaluation/multi95/example"
        pair = parser.provider((files95 / "azure.json").read_bytes()) | parser.provider((files95 / "azure.csv").read_bytes())
        azure = monthly.evaluate(pair, [], instant.date())
        register = BudgetWatch.objects.get(workspace=bay.workspace)
        from . import full_bill
        from .models import CostReview
        whole = full_bill.read((settings.ROOT / "evaluation/full96/example/azure-full.csv").read_bytes())
        if os.environ.get("YAWN_SCALE_RESTORE") == "1":
            from tempfile import TemporaryDirectory
            from evaluation.files97.scale import generate
            with TemporaryDirectory() as directory:
                path = Path(directory) / "scale.csv.gz"
                generate(path, 500_000)
                with path.open("rb") as upload:
                    upload.size = path.stat().st_size
                    whole = parser.full(upload, local=True)
            require(whole["count"] == 500_000 and whole["total"] == "16747017",
                    "Scale fixture does not match the independent control")
        pages = whole.pop("pages")
        CostReview.objects.create(watch=register, provider="Azure", month=whole["start"], revision=1,
                                  summary=whole, pages=pages)
        register.azure_reviews = [dict(azure, saved=instant.isoformat())]
        register.save()
    before = snapshot()
    retention.erase(a, 2)
    with transaction.atomic():
        confirmation = retention.closure_state(store._workspace(d, write=True))
    retention.erase(d, 1, closing=confirmation)
    reader_id = reader.user_id
    reader.delete()
    after = snapshot()
    print("Encrypted backup bytes", (vault() / f"{after}.backup").stat().st_size,
          "cloud rows", whole["count"])

    def inspect(blocked):
        with transaction.atomic():
            watch_row = BudgetWatch.objects.get(workspace=store._workspace(bay))
            restored_cloud = CostReview.objects.get(watch=watch_row)
            require(restored_cloud.summary == whole and restored_cloud.pages == pages,
                    "Multi-service source evidence changed during recovery")
            recovered = watch_row.invoices[-1]
            require(watch_row.azure_reviews == [dict(azure, saved=instant.isoformat())] and
                    "minus exported charges 9000" in monthly.brief(watch_row.azure_reviews[-1], None),
                    "Azure review changed during recovery")
            require(recovered["doc"] == doc and recovered["usage"] == event.pk and
                    invoice_math.compare(recovered["doc"], watch.read(bay)["cost_report"]) == "2400",
                    "Monthly invoice evidence changed during recovery")
        costs = watch.read(fir)
        source = store.get(fir, invoice.pk).data
        check = close_math.compare(native_cost.evidence(costs["cost_report"]), source["service"])
        require(costs["cost_report"] == report and source == invoice.data and
                close_math.bind(check, costs, source)["difference"] == "2400",
                "Native costs or independent statement changed during recovery")
        restored = store.get(cedar, statement.pk)
        require(restored.close_check == statement.close_check and
                close_math.bind(restored.close_check["pair"], watch.read(cedar), restored.data)["difference"] == "2400",
                "Bound service close changed during recovery")
        require(not Membership.objects.filter(workspace_id=d.workspace_id).exists()
                and Workspace.objects.get(pk=d.workspace_id).name == ""
                and Audit.objects.filter(workspace_id=d.workspace_id, action__startswith=retention.CLOSED).exists(),
                "Closed workspace returned")
        require(not store.history(a), "Deleted history returned")
        require(not watch.read(a)["history"] and not watch.read(a)["due"], "Deleted budget returned")
        require(watch.read(b) == monitoring, "Restored budget or warning changed")
        require(watch.read(c) == accepted and not ingest.read(c)["connected"],
                "Restoration changed accepted evidence or revived a connection")
        with transaction.atomic():
            require(not AgentPlan.objects.filter(workspace=store._workspace(a)).exists(),
                    "Deleted capacity plan returned")
            plan = AgentPlan.objects.get(workspace=store._workspace(b))
            require(plan.inputs == ASTER and plan.growth == 50, "Saved capacity plan changed")
        require(not Membership.objects.filter(user_id=reader_id).exists(), "Removed seat returned")
        require(not any(user.has_usable_password() for user in User.objects.all()),
                "Recovered local passwords are usable")
        require(not jobs.recent(a), "Queued import returned")
        require(brief(c) == source_text and not jobs.recent(c), "Decision or transient state mismatch")
        require(brief() == text, "Corrected review is not byte-identical")
        require(store.get(b, expected.pk).version == 2, "Wrong revision after recovery")
        require(Audit.objects.filter(workspace=a.workspace, action="Billing data deleted").exists(),
                "Deletion evidence missing")
        try:
            store.get(a, old.pk)
        except Http404:
            pass
        else:
            raise RuntimeError("Foreign evidence returned")

    # This cluster was just created by rehearse.sh. Only the encrypted
    # archives and the separate recovery controls remain available.
    socket = connection.settings_dict["HOST"]
    source = str(settings.STATE / "db")
    connection.close()
    pg(socket, "pg_ctl", "-D", source, "-m", "fast", "-w", "stop")
    print("Disposable source stopped")
    try:
        try:
            verify(prior)
        except Outdated:
            print("PASS · pre-correction dump restored but blocked by financial reconciliation")
        else:
            raise RuntimeError("Pre-correction archive incorrectly passed reconciliation")

        # Keep the first verified database alive while exercising a second
        # read-only route. Neither target serves traffic or receives user writes.
        def cutover(blocked):
            require(blocked, "Expected deletion replay on rollback target")
            inspect(blocked)
            fallback = connection.settings_dict["HOST"]

            def candidate(replayed):
                require(not replayed and connection.settings_dict["HOST"] != fallback,
                        "Wrong candidate target")
                inspect(replayed)

            with override_settings(STATE=state, RECEIPT_FILE=receipt_file):
                result = verify(after, candidate)
            print(json.dumps(result))
            require(result["restore_seconds"] <= 4*3600 and 0 <= result["snapshot_age_seconds"] <= 900,
                    "Proposed local recovery target missed")
            require(connection.settings_dict["HOST"] == fallback, "Rollback route lost")
            inspect(blocked)
            require(connection.connection.info.host == fallback, "Rollback read used wrong cluster")

        result = verify(before, cutover)
        print(json.dumps(result))
        require(result["restore_seconds"] <= 4*3600 and 0 <= result["snapshot_age_seconds"] <= 900,
                "Proposed local recovery target missed")
        require(connection.settings_dict["HOST"] == socket, "Source route lost")
        print("PASS · read-only rehearsal switched between isolated targets and rolled back")
    finally:
        pg(socket, "pg_ctl", "-D", source, "-l", os.devnull, "-o",
           f"-k {socket} -h '' -p 5432 -c log_min_error_statement=panic -c log_min_messages=panic",
           "-w", "start")
    require(brief(c) == source_text and brief() == text and not store.history(a), "Source changed during recovery")
    require(Invitation.objects.exists() and User.objects.filter(is_active=True).exists(),
            "Source access changed during rehearsal")
    # A transport error must stop before a restore is attempted.
    archive = vault() / f"{before}.backup"
    archive.write_bytes(archive.read_bytes()[:80])
    try:
        verify(before)
    except InvalidToken:
        print("PASS · incomplete archive rejected before PostgreSQL restore")
    else:
        raise RuntimeError("Incomplete archive accepted")
    print("PASS · closed workspace remains unnamed and inaccessible after replay")
    print("PASS · source decision and brief preserved byte for byte without temporary jobs")
    print("PASS · two isolated restores, correction preserved, deletion replayed once, "
          "access reset and source unchanged")


if __name__ == "__main__":
    run()
