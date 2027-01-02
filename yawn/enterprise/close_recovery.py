"""Restore a late supplier correction, issued copies, open work and an erasure in quarantine."""
from hashlib import sha256
import json
import os
from datetime import timedelta
from pathlib import Path
from time import monotonic

from .recovery import CUSTODY, Outdated, checkpoint, require, snapshot, verify


def run():
    import django
    os.umask(0o077)
    os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
    django.setup()
    from django.conf import settings
    from django.contrib.auth.models import User
    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.db import transaction
    from django.test import Client
    from django.test.utils import setup_test_environment
    from django.utils import timezone
    from pilot import store
    from . import retention
    from .models import Audit, BriefIssue, CaseResponse, CloseEvent, CostReview, Membership, ReviewCase, Workspace

    root = settings.ROOT
    require(Path.cwd().resolve() == root and os.environ.get("YAWN_DISPOSABLE") == str(root)
            and not (root / ".git").exists() and not (root.parent / ".git").exists() and not settings.RECEIPT_FILE
            and not Workspace.objects.exists() and not User.objects.exists(),
            "Use the disposable empty checkout from rehearse.sh close")
    for name in CUSTODY:
        location = settings.STATE.parent / name
        location.mkdir(mode=0o700)
        os.environ[name] = str(location)
    setup_test_environment()
    monthly = "/budget/full/"
    delivery = (root / "evaluation/full96/example/azure-full.csv").read_bytes()
    may = (root / "evaluation/full96/example/may.csv").read_bytes()
    corrected = (root / "evaluation/multi95/example/azure.json").read_bytes()
    open_invoice = corrected.replace(b"189000", b"196240").replace(b"15120", b"15699.2").replace(
        b"204120", b"211939.2")

    def login(name, workspace=None):
        user = User.objects.create_user(name + "@example.test")
        member = Membership.objects.create(user=user, workspace=workspace or Workspace.objects.create(name=name),
                                           can_export=False, role="reviewer" if workspace else "owner")
        client = Client()
        client.force_login(user)
        require(client.post("/choose/", {"action": "open", "membership": member.pk}).status_code == 302,
                "Fixture login failed")
        return member, client

    def post(client, page, action, raw=None, *, path=monthly, **kwargs):
        fields = dict(token=page.context["token"], action=action, **kwargs)
        if raw:
            fields["source"] = SimpleUploadedFile("sample.csv", raw)
        result = client.post(path, fields)
        require(result.status_code in (200, 302), "Fixture operation failed · " + action)
        return result

    def save(client, path, raw, *, invoice=False):
        page = post(client, client.get(path), "invoice" if invoice else "preview", raw)
        return post(client, page, "match" if invoice else "save", None if invoice else raw,
                    confirm="yes", corrected="yes").url

    owner, client = login("cedar")
    reviewer, peer = login("analyst", owner.workspace)
    closed_owner, closed = login("oak")
    checker, reader = login("checker", closed_owner.workspace)
    confirmed = save(closed, save(closed, monthly, delivery), corrected, invoice=True)
    row = closed.get(confirmed).context["selected"]
    period = f"/desk/{row.pk}/"
    post(closed, closed.get(period), "request", path=period, assignee=checker.pk,
         due=str(timezone.now().date() + timedelta(days=2)))
    review = reader.get(period).context["row"].check
    task = f"/cases/{review.pk}/"
    post(reader, reader.get(task), "respond", path=task, confirm="yes", finding="verified",
         note="Checked the original export and invoice.")
    post(closed, closed.get(task), "resolve", path=task, confirm="yes", note="Amounts agree.")
    post(closed, closed.get(period), "close", path=period, confirm="yes")
    decision = closed.get(period).context["row"]
    receipt = closed.get(period + f"?receipt={decision.last.pk}").json()["record"]
    closed_document = closed.get(decision.issue.url + "?download=1").content
    require(decision.closed and receipt["document_sha256"] == sha256(closed_document).hexdigest(),
            "Close receipt differs")
    erased, other = login("pine")
    save(other, monthly, delivery)
    post(other, other.get(monthly), "issue")
    april = save(client, monthly, delivery)
    april = save(client, april, open_invoice, invoice=True)
    latest = client.get(april).context["selected"]
    cases = f"/cases/?review={latest.pk}"
    case = post(client, client.get(cases), "create", path=cases, topic="invoice", assignee=reviewer.pk,
                respond="yes", due=str(timezone.now().date() + timedelta(days=1)),
                question="Explain the subtotal difference.").url
    post(peer, peer.get(case), "respond", path=case, confirm="yes",
         finding="disputed", note="Request a correction.")
    post(client, client.get(case), "resolve", path=case, confirm="yes", note="Supplier notified in simulation.")
    may_url = save(client, monthly, may)
    first = post(client, client.get(may_url), "issue").url
    original = client.get(first + "?download=1").content
    require(b"7,240 USD" in original and b"186,500 USD" in original, "Original controls differ")
    before = snapshot()
    save(client, april, corrected, invoice=True)
    revised = post(client, client.get(may_url), "issue").url
    updated = client.get(revised + "?download=1").content
    require(b"Difference cleared arithmetically" in updated and b"+6,500 USD" in updated,
            "Revision controls differ")
    require(other.get(first).status_code == 404 and peer.get(first).status_code == 403,
            "Archive permissions changed")
    with transaction.atomic():
        store._workspace(owner)
        source = list(CostReview.objects.order_by("pk").values_list("summary__digest", "invoice__digest"))
    after = snapshot()
    count = Audit.objects.count()
    erased.workspace.refresh_from_db()
    retention.erase(erased, erased.workspace.generation)
    checkpoint()

    def inspect(replayed):
        require(replayed and not Membership.objects.filter(role="reviewer").exists(),
                "Transient access or deletion failure")
        with transaction.atomic():
            store._workspace(owner)
            copies = list(BriefIssue.objects.order_by("number").values_list("document", flat=True))
            require([doc.encode() for doc in copies] == [original, updated], "Issued copy changed")
            require(ReviewCase.objects.get().status == "reopened"
                    and CaseResponse.objects.get().finding == "disputed", "Case history changed")
            restored = list(CostReview.objects.order_by("pk"))
            require([(r.summary["digest"], r.invoice["digest"] if r.invoice else None)
                     for r in restored] == source, "Source changed")
            require(restored[-1].invoice["before"] == "189000" and restored[-2].summary["ai"] == "186500",
                    "Corrected amounts differ")
            store._workspace(closed_owner)
            require(CloseEvent.objects.get(kind="closed").detail == receipt
                    and BriefIssue.objects.get().document.encode() == closed_document
                    and CaseResponse.objects.get().finding == "verified", "Closed decision differs")
            store._workspace(erased)
            require(not CostReview.objects.exists() and not BriefIssue.objects.exists(),
                    "Erased evidence returned")

    try:
        verify(before)
    except Outdated:
        pass
    else:
        raise RuntimeError("A pre-correction archive passed reconciliation")
    started = monotonic()
    result = verify(after, inspect)
    elapsed = monotonic() - started
    require(elapsed <= 900 and result["matched_audit_events"] == count and not result["promoted"],
            "Restore target or audit count missed")
    print(json.dumps(dict(result, verified_monthly_reviews=len(source) + 2, verified_issues=3,
                          verified_closes=1, reopened_cases=1,
                          stale_snapshot_refused=True, end_to_end_seconds=round(elapsed, 3))))


if __name__ == "__main__":
    run()
