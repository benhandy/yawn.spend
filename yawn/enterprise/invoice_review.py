"""Owner-reviewed monthly invoice arithmetic. Never inserts a daily Spending row."""
from pathlib import Path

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
from . import decision_close, governance, ingest, invoice_history, invoice_math, issued, monitor, ops, parser, watch
from .models import BudgetEvent, BudgetWatch

URL = "/budget/invoice/"


def source(seat, state, now):
    if not state["policy"]:
        return None, "Start with the original AWS cost export."
    if not state.get("native"):
        return None, "This cycle needs a finalized AWS CUR with bill/InvoiceId. Keep daily evidence separate."
    coverage, warning, _ = monitor.signals(state, ingest.read(seat, now=now), now, True)
    if warning or coverage["status"] != "closed" or state["result"]["status"] != "closed":
        return None, "Resolve pending changes and close all UTC days before comparing."
    event = BudgetEvent.objects.filter(workspace=seat.workspace, action="import").order_by("-pk").first()
    report = event.snapshot.get("cost_report") if event else None
    if (not report or report["digest"] != state["native"] or report["rows"] != state["rows"]
            or report["rule"] != "cost-v1" or not report.get("invoice")):
        return None, "Request the final AWS CUR with bill/InvoiceId on every row. If the original layout lacked that column, export your review and archive the cycle first."
    return event, ""


def trend(workspace, records, current):
    result = invoice_history.adjacent(records, current)
    if result:
        last = BudgetEvent.objects.filter(workspace=workspace, action="import",
                                          snapshot__policy__start=result["start"]).order_by("-pk").first()
        if last and last.pk == result["usage"]:
            return result


def brief(record, report, forecast, adjacent=None, decision=None, change=None):
    doc = record["doc"]
    lines = ["Monthly invoice review · fictional data · " + doc["rule"], record["saved"],
             f"Invoice revision {record['version']} · Budget import {record['usage']}",
             f"{doc['start']} to {doc['end']} UTC · {doc['issuer']} · {doc['payer']}",
             "", "01   Monthly comparison",
             "Pretax minus reported cost · USD " + record["delta"],
             "Pretax invoice · USD " + doc["before"] + " · CUR unblended usage " + report["total"],
             "Compare remaining services and rate adjustments against itemized charges." if record["delta"] != "0"
             else "Equal totals. Confirm that both documents cover the same services.",
             "Monthly comparison only. No proof of complete coverage, daily attribution, authenticity, payment or savings."]
    lines.extend(invoice_history.change_lines(change))
    lines.extend(decision_close.brief(decision))
    lines.extend(["", "02   Supporting evidence",
                  "InvoiceSummaries[0] · InvoiceId " + doc["ref"], "JSON SHA-256 " + doc["digest"],
                  "BaseCurrencyAmount · USD",
                  "TotalAmountBeforeTax " + doc["before"], "AmountBreakdown.Taxes.TotalAmount " + doc["tax"],
                  "TotalAmount " + doc["total"], "CUR SHA-256 " + report["digest"], report["label"]])
    for row in report["lines"]:
        lines.append("Row {number} · {ref} · {start} to {end} exclusive · USD {amount}".format(**row))
    lines.extend(["", "03   Forecast history"])
    for title, items in forecast.get("blocks", []):
        lines.extend([title, *items])
    lines.append(forecast.get("note") or "No eligible pre-close forecast available.")
    if adjacent:
        lines.extend(["Prior month · " + adjacent["prior_ref"],
                      f"CUR total change USD {adjacent['change']} · pretax change USD {adjacent['pretax']}",
                      f"Daily pace {adjacent['direction']} · {adjacent['previous']} / {adjacent['days'][0]} "
                      f"versus {report['total']} / {adjacent['days'][1]} USD"])
    return "\n".join(lines) + "\n"


def parse_upload(request):
    upload = request.FILES.get("invoice")
    check(upload and not ops.paused(), "Choose an invoice while imports are enabled.")
    if getattr(settings, "SHARED_REHEARSAL", False):
        from . import entitlements, shared
        check(shared.admit("preview", upload.size, entitlements.limit("MB_PER_MINUTE") * 1_000_000),
              "The preview service is busy. Try again in a minute.")
    return parser.invoice(upload.read(), Path(upload.name).suffix[1:].lower())


def candidate(doc, event, notice, previous, records, now):
    check(doc["end"] < str(now.date()), "Wait for the invoice month to close.")
    check(not any(row["doc"]["ref"] == doc["ref"] and row["doc"]["start"] != doc["start"]
                  for row in records), "This invoice ID already belongs to another month.")
    if previous:
        check(all(previous["doc"][k] == doc[k] for k in ("issuer", "payer")),
              "Account or issuer changed. Keep different accounts separate.")
    if not event:
        check(not previous or not previous["usage"], notice)
        return dict(doc=doc, usage=None, cost=None, scope=None, delta=None)
    report = event.snapshot["cost_report"]
    delta = invoice_math.compare(doc, report)
    return dict(doc=doc, usage=event.pk, cost=report["total"], scope=report["label"],
                delta=("+" if delta[0] != "-" and delta != "0" else "") + delta)


def persist(seat, register, records, previous, row, post, now):
    check(not ops.paused() and post.get("confirm") == "yes", "Review the documents and confirm before saving.")
    check(len(records) < 120, "The local invoice register is full. All accepted checks are unchanged.")
    version = 1
    if previous:
        check(previous["doc"]["digest"] != row["doc"]["digest"] or previous["usage"] != row["usage"],
              "This revision is already saved.")
        if previous["doc"]["digest"] != row["doc"]["digest"]:
            check(post.get("corrected") == "yes", "Verify the source correction before replacing this invoice.")
        version = previous["version"] + 1
    if not register:
        register = BudgetWatch(workspace=seat.workspace)
    register.invoices = records + [dict(row, version=version, saved=now.isoformat())]
    register.save()
    seat.workspace.generation += 1
    seat.workspace.save(update_fields=["generation"])
    ops.audit(seat, "invoice.checked" if row["usage"] else "invoice.received")


@login_required
@require_http_methods(["GET", "POST"])
def review(request):
    seat = store.member(request.user, request.session)
    post = request.method == "POST"
    action = request.POST.get("action") if post else ""
    preview, error, pdf = None, "", None
    if post and action != "export" and seat.role != "owner":
        raise PermissionDenied
    if action == "preview":
        try:
            _read(request, seat, "invoice")
            item = parse_upload(request)
            if "pages" in item:
                pdf = item
            else:
                preview = item
        except store.Conflict:
            return render(request, "changed.html", _context(seat, []), status=409)
        except ValueError as exc:
            error = str(exc)
        except RuntimeError:
            error = "The invoice reader could not finish. Request the original structured summary."
    with transaction.atomic():
        return locked(request, seat, action, preview, error, pdf)


def locked(request, seat, action, preview, error, pdf):
    from .models import Workspace
    Workspace.objects.select_for_update().get(pk=seat.workspace_id)
    seat = store.member(request.user, request.session)
    workspace = seat.workspace = store._workspace(seat)
    now = timezone.now()
    ctx = _context(seat, [])
    state = watch.read(seat, history_limit=1, include_issued=True)
    register = BudgetWatch.objects.filter(workspace=workspace).first()
    records = (register.invoices or []) if register else []
    latest = {row["doc"]["start"]: row for row in records}
    event, notice = source(seat, state, now)
    report = event.snapshot["cost_report"] if event else None
    active = state["policy"].get("start")
    selected = latest.get(active) if active else records[-1] if records else None
    forecast = issued.describe(state.get("issued")) if event else {}
    export = governance.may_export(seat)
    version = [seat.pk, state["version"], invoice_math.RULE]
    token_doc = None
    try:
        if request.method == "POST":
            if action != "export" and not ctx["owner"] or action == "export" and not export:
                raise PermissionDenied
            _, (original, signed) = _read(request, seat, "invoice")
            if original != version or any(len(v) != 1 for _, v in request.POST.lists()):
                raise store.Conflict
            if action == "save":
                if not signed:
                    raise store.Conflict
                preview = signed
            elif action not in ("preview", "export"):
                raise store.Conflict
        current = False
        if selected and event and selected["usage"] == event.pk:
            current = candidate(selected["doc"], event, notice, selected, records, now)
            check(all(selected[k] == v for k, v in current.items()), "Source changed. Check both exports again.")
        decision = decision_close.review(BudgetEvent.objects.filter(workspace=workspace), state, report,
                                         invoice=selected) if current else None
        adjacent = trend(workspace, records, selected) if current else None
        if action == "export":
            if not current:
                raise store.Conflict
            ops.audit(seat, "invoice.export")
            change = invoice_history.change(records, selected, state["policy"]["limit"])
            name = f'invoice-{selected["doc"]["start"]}-v{selected["version"]}.txt'
            return HttpResponse(brief(selected, report, forecast, adjacent, decision, change),
                                content_type="text/plain; charset=utf-8",
                                headers={"Content-Disposition": f'attachment; filename="{name}"'})
        if current:
            ctx.update(saved=selected, adjacent=adjacent, decision_close=decision)
        if (request.method == "GET" and "choose" not in request.GET and selected and event
                and not current and ctx["owner"]):
            preview = selected["doc"]
        if preview:
            check(not active or active == preview["start"], "This is a different month. Check the selected cycle.")
            previous = latest.get(preview["start"])
            row = candidate(preview, event, notice, previous, records, now)
            check(event or not active, notice)
            if action == "save":
                persist(seat, register, records, previous, row, request.POST, now)
                return redirect(URL)
            check(not previous or previous["doc"]["digest"] != preview["digest"] or previous["usage"] != row["usage"],
                  "This invoice is already saved.")
            token_doc = preview
            ctx.update(candidate=row, previous=previous, replacing=previous and previous["doc"]["digest"] != preview["digest"])
    except store.Conflict:
        return render(request, "changed.html", ctx, status=409)
    except ValueError as exc:
        error = str(exc)
    if getattr(settings, "DEMO_MODE", False) and ctx["owner"]:
        from . import demo
        ctx["cedar"] = demo.cedar(seat)
    ctx["shown"] = ctx.get("candidate") or ctx.get("saved") or selected
    if report and (ctx.get("candidate") or ctx.get("saved")):
        ctx["invoice_change"] = invoice_history.change(records, ctx["shown"], state["policy"]["limit"])
    ctx.update(error=error, notice=notice, pdf=pdf, report=report, forecast=forecast, can_export=export,
               selected=selected, records=records[::-1], token=_issue(request, seat, "invoice", [version, token_doc]))
    return render(request, "invoice.html", ctx, status=422 if error else 200)
