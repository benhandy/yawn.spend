"""Bounded, point-in-time owner export. No query or storage access after leaving the lock."""
from hashlib import sha256
import json
from tempfile import SpooledTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from pilot import store
from pilot.views import _context, _issue, _read
from . import briefs, full_history, ops, retention
from .models import BriefIssue, CaseEvent, CaseResponse, CloseEvent, CostReview, ReviewCase

PURPOSE = "monthly-records-v1"
MAX_BYTES = 512_000_000


def encode(value):
    return (json.dumps(value, cls=DjangoJSONEncoder, sort_keys=True, ensure_ascii=False)+"\n").encode()


def rows(pages):
    for page in pages:
        for row in full_history.page_rows(page):
            yield encode(row)


def write_bundle(dest, owner):
    remaining = MAX_BYTES
    inventory = {}
    scope = dict(watch_id=owner.workspace_id)
    with ZipFile(dest, "w", compression=ZIP_DEFLATED, compresslevel=2) as archive:
        def add(path, chunks):
            nonlocal remaining
            digest = sha256()
            size = 0
            with archive.open(path, "w") as entry:
                for chunk in chunks:
                    remaining -= len(chunk)
                    if remaining < 0:
                        raise OSError("Archive budget exceeded")
                    digest.update(chunk)
                    size += len(chunk)
                    entry.write(chunk)
            inventory[path] = dict(bytes=size, sha256=digest.hexdigest())

        for review in CostReview.objects.filter(**scope).order_by("pk").values().iterator(chunk_size=1):
            prefix = f"reviews/{review['id']}/"
            add(prefix+"rows.jsonl", rows(review.pop("pages")))
            add(prefix+"evidence.json", [encode(review)])
        for item in BriefIssue.objects.filter(**scope).order_by("pk").iterator(chunk_size=1):
            name = f"issues/{item.pk}"
            add(name+".txt", [item.document.encode()])
            add(name+".json", [encode(dict(id=item.pk, identifier=item.identifier, issued=item.issued,
                provider=item.provider, month=item.month, number=item.number, issuer=item.issuer,
                review=item.review, basis=item.basis, previous=item.previous, inputs=item.inputs))])
        for name, model in (("investigations", ReviewCase), ("activity", CaseEvent),
                            ("findings", CaseResponse), ("decisions", CloseEvent)):
            query = model.objects.filter(**scope).order_by("pk").values().iterator(chunk_size=100)
            add(name+".jsonl", (encode(r) for r in query))
        manifest = encode(dict(
            schema="yawn.monthly.v1", workspace=owner.workspace_id, as_of=timezone.now(), files=inventory,
            currency="USD", amounts="Decimal strings. Preserve signs and precision.",
            rows=["combined_csv_row", "zero_based_summary_group", "day", "line_or_meter",
                  "resource_digest", "amount", "optional_measurement_or_interval"],
            scope="Retained monthly evidence and local decisions. Original uploads are not retained. "
                  "Use the highest issue number per provider and month, then recheck live status. "
                  "Digests can detect changes but cannot authenticate suppliers. Store securely."))
        if len(manifest) > remaining:
            raise OSError("Archive budget exceeded")
        archive.writestr("manifest.json", manifest)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def records(request):
    owner = briefs.access(request)
    if owner.role != "owner":
        raise PermissionDenied
    ctx = _context(owner, [])
    state = [owner.pk, retention.closure_state(owner.workspace)]
    ctx.update(workspace_id=owner.workspace_id, inventory=retention.inventory(owner.workspace), token=_issue(request, owner, PURPOSE, state))
    if request.method == "GET":
        return render(request, "monthly_records.html", ctx)
    try:
        if (request.POST.getlist("confirm") != ["yes"] or len(request.POST.getlist("token")) != 1
                or _read(request, owner, PURPOSE)[1] != state or ops.paused()):
            raise store.Conflict
    except store.Conflict:
        ctx["error"] = "The selection changed or the form expired. Review the latest counts before downloading."
        return render(request, "monthly_records.html", ctx, status=409)
    output = SpooledTemporaryFile(max_size=2_000_000, mode="w+b")
    try:
        write_bundle(output, owner)
        output.seek(0)
        ops.audit(owner, "monthly.exported")
        return FileResponse(output, as_attachment=True, filename=f"monthly-{owner.workspace_id}.zip")
    except OSError:
        output.close()
        transaction.set_rollback(True)
        ctx["error"] = "Archive unavailable. Check temporary space and the 512 MB expanded limit. No file was sent."
        return render(request, "monthly_records.html", ctx, status=503)
    except BaseException:
        output.close()
        raise
