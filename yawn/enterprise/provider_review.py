"""One file per bounded upload. Hold only a signed projection between steps."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from evidence.ingest import check
from pilot import store
from pilot.views import _context, _issue, _read
from . import governance, invoice_math, invoice_review, monthly, ops, parser, watch
from .models import BudgetWatch, Workspace

URL = "/budget/providers/"
PURPOSE = "providers-v1"


def upload(request):
    file = request.FILES.get("document")
    check(file and not ops.paused(), "Choose a document while imports are enabled.")
    if getattr(settings, "SHARED_REHEARSAL", False):
        from . import entitlements, shared
        check(shared.admit("preview", file.size, entitlements.limit("MB_PER_MINUTE") * 1_000_000),
              "The preview service is busy. Try again in a minute.")
    return parser.provider(file.read())


def active_aws(seat, register, now):
    if not register or not register.invoices:
        return
    event, _ = invoice_review.source(seat, watch.read(seat, history_limit=1), now)
    if event:
        cost = event.snapshot["cost_report"]
        row = next((r for r in reversed(register.invoices) if r["doc"]["start"] == cost["start"]), None)
        if row and row["usage"] == event.pk and row["cost"] == cost["total"]:
            delta = invoice_math.compare(row["doc"], cost)
            if delta == row["delta"].removeprefix("+"):
                return row


@login_required
@require_http_methods(["GET", "POST"])
def review(request):
    seat = store.member(request.user, request.session)
    action = request.POST.get("action") if request.method == "POST" else ""
    data, error = {}, ""
    try:
        if action == "preview":
            if seat.role != "owner":
                raise PermissionDenied
            _read(request, seat, PURPOSE)
            try:
                data = upload(request)
            except ValueError as exc:
                error = str(exc)
            except RuntimeError:
                error = "The reader could not finish. Request a smaller original export."
        with transaction.atomic():
            return locked(request, seat, action, data, error)
    except store.Conflict:
        return render(request, "changed.html", _context(seat, []), status=409)


def locked(request, seat, action, data, error):
    Workspace.objects.select_for_update().get(pk=seat.workspace_id)
    seat = store.member(request.user, request.session)
    workspace = seat.workspace = store._workspace(seat)
    now = timezone.now()
    register = BudgetWatch.objects.filter(workspace=workspace).first()
    records = (register.azure_reviews or []) if register else []
    current = {r["doc"]["start"]: r for r in records}
    ctx = _context(seat, [])
    export = governance.may_export(seat)
    pair = {}
    key = request.GET.get("month", max(current, default=""))
    selected = current.get(key)
    if request.method == "POST":
        if action == "export" and not export or action != "export" and not ctx["owner"]:
            raise PermissionDenied
        _, (member, key, pair) = _read(request, seat, PURPOSE)
        if member != seat.pk or any(len(v) != 1 for _, v in request.POST.lists()):
            raise store.Conflict
        selected = current.get(key)
        if action == "export":
            if not selected or pair:
                raise store.Conflict
            ops.audit(seat, "azure.export")
            return HttpResponse(monthly.brief(selected, monthly.change(records, selected)),
                                content_type="text/plain; charset=utf-8",
                                headers={"Content-Disposition": 'attachment; filename="azure-review.txt"'})
        try:
            if action == "preview":
                check(len(pair) < 2, "Start again to change this preview.")
                if data:
                    check(not pair or not (pair.keys() & data.keys()) and "reading" not in data,
                          "Choose the other Azure document or start again.")
                    item = next(iter(data.values()))
                    check(item["end"] < str(now.date()), "Wait until the reporting period has closed.")
                    if "reading" in data:
                        ctx.update(data)
                    elif pair:
                        candidate = monthly.evaluate(pair | data, records, now.date())
                        pair.update(data)
                        ctx.update(candidate=candidate)
                    else:
                        pair = data
            elif action == "save" and len(pair) == 2:
                candidate = monthly.evaluate(pair, records, now.date())
                ctx.update(candidate=candidate)
                check(not ops.paused() and request.POST.get("confirm") == "yes",
                      "Confirm the original documents and their scope before saving.")
                check(candidate["version"] == 1 or request.POST.get("corrected") == "yes",
                      "Check the corrected source before replacing the prior review.")
                check(len(records) < 60, "The Azure register has reached 60 revisions. Saved evidence is unchanged.")
                register = register or BudgetWatch(workspace=workspace)
                register.azure_reviews = records + [dict(candidate, saved=now.isoformat())]
                register.save()
                workspace.generation += 1
                workspace.save(update_fields=["generation"])
                ops.audit(seat, "azure.checked")
                return redirect(URL + "?month=" + pair["doc"]["start"])
            else:
                raise store.Conflict
        except ValueError as exc:
            error = str(exc)
    if getattr(settings, "DEMO_MODE", False) and ctx["owner"]:
        from . import demo
        ctx["cedar"] = demo.cedar(seat)
    row = ctx.get("candidate") or (selected if not pair and not ctx.get("reading") else None)
    if row:
        ctx.update(row=row, previous=current.get(row["doc"]["start"]), prior=monthly.change(records, row))
    if not pair and not ctx.get("reading"):
        ctx["aws"] = active_aws(seat, register, now)
    ctx.update(error=error, pair=pair, can_export=export, selected=selected,
               records=records[::-1], token=_issue(request, seat, PURPOSE, [seat.pk, key, pair]))
    return render(request, "providers.html", ctx, status=422 if error else 200)
