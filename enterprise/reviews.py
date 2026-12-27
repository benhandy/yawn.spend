"""Current snapshots only. Never silently substitute a different comparison."""
import secrets
import sqlite3
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from django.db import DatabaseError, transaction
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from pilot import finance, store
from pilot.report import render_brief
from pilot.views import _context, _owner, _issue, _read, _revision_ids
from . import followup, governance, jobs, ops, periods, preflight, retention, weekday


@login_required
@require_GET
def practice(request, original=False):
    member = _owner(request)
    folder = settings.ROOT / "examples" / ("pilot" if original else "enterprise-v1")
    files = ("aster.csv", "aster.xlsx") if original else ("previous.csv", "current.xlsx")
    bills = [finance.parse((folder / name).read_bytes(), name.split(".")[-1]) for name in files]
    context = _context(member, [])
    context.update(periods=bills, original=original, result=finance.review(*bills, include_match=True))
    return render(request, "practice.html", context)


@login_required
@require_GET
def sample(request, name):
    _owner(request)
    if name not in {"previous.csv", "current.xlsx", "next.csv"}:
        raise Http404
    path = settings.ROOT / "examples" / "enterprise-v1" / name
    return FileResponse(path.open("rb"), as_attachment=True, filename=name)


def show(request, member, pk=None, *, error="", status=200):
    history = store.history(member)
    selected = periods.select(history, request.GET, pk) if not error else history[:2][::-1]
    data = [row.data for row in selected]
    context = _context(member, history)
    from . import daily_review, forecast_evidence, ingest, watch, monitor, watch_report
    landing = pk is None and "earlier" not in request.GET and not error
    budget = watch.read(member, history_limit=30 if landing else 1)
    now = timezone.now()
    source = ingest.read(member, now=now)
    coverage, warning, context["feed"] = monitor.signals(budget, source, now, context["owner"])
    if budget.get("policy"):
        context.update(budget_scope=budget["policy"], recorded=budget["result"].get("used"))
    if budget["active"] or budget["error"] or warning:
        headline = budget["result"]["headline"]
        if not warning and coverage["current"]:
            decision = forecast_evidence.decision(budget["policy"], budget["result"])
            if decision and budget["result"]["status"] == "projected":
                headline = decision["summary"]
        elif coverage["status"] == "delayed":
            headline = coverage["detail"] + " " + coverage["action"] + " Last estimate · " + headline
        if budget.get("priority"):
            headline = budget["priority"] + " · " + headline
        context["observing"] = budget.get("priority") == "Watch" and not warning
        context["budget_notice"] = (f"{warning} Last accepted review · {headline}"
                                    if warning and budget["active"] else warning or headline)
    if budget.get("note"):
        context.update(budget_stage=watch_report.stage(budget), budget_note=budget["note"],
                       budget_followup=budget.get("followup"),
                       budget_due=bool(budget.get("followup") and budget["followup"] <= str(timezone.now().date())))
    if len(history) == 3 and len(selected) == 2:
        # Same revision-bound links as the full chooser, including non-adjacent periods.
        ends = [r.end for r in history]
        compact = len({d.month for d in ends}) == 3 and len({d.year for d in ends}) == 1
        context["shortcuts"] = [
            dict(before=history[i], after=history[j],
                 active=selected == [history[i], history[j]],
                 style="M" if compact else "j M Y")
            for i, j in ((2, 1), (1, 0), (2, 0))
        ]
    owner = context["owner"]
    imports = jobs.recent(member) if owner else []
    paused = ops.paused()
    items = followup.records(history)
    if owner and not paused:
        from . import full_review, watch_input
        context["month_ticket"] = _issue(request, member, full_review.PURPOSE,
                                         [member.pk, "", None, None, None])
        if not budget["policy"]:
            context.update(start_form=watch_input.Policy(), start_ticket=_issue(
                request, member, "budget", [member.pk, budget["version"], source["version"]]))
    if landing and budget["policy"]:
        context["day"] = daily_review.overview(budget, coverage, warning, context["feed"], now.date(), owner)
        if context["day"]["closed"]:
            from . import close_review
            from .models import Workspace
            # Never combine a newly replaced statement with an older usage or
            # source selection while rendering the returning owner's summary.
            with transaction.atomic():
                Workspace.objects.select_for_update().get(pk=member.workspace_id)
                latest = watch.read(member, history_limit=1)
                live = ingest.read(member, now=now)
                if latest["version"] == budget["version"] and live["version"] == source["version"]:
                    context.update(close_review.overview(member, latest, live, now, with_rows=True))
                    context["close_exception"] = context.get("settlement", {}).get("label")
                else:
                    context["close_exception"] = "Recheck the bill"
        if context["day"]["can_try"]:
            context["scenario_token"] = _issue(request, member, "budget",
                                               [member.pk, budget["version"], source["version"]])
    if landing:
        from .models import CostReview
        with transaction.atomic():
            workspace = store._workspace(member)
            context["cloud_review"] = (CostReview.objects.filter(watch_id=workspace.pk)
                                       .only("pk", "month", "provider", "revision", "summary", "invoice")
                                       .order_by("-month", "-pk").first())
            monthly = context["cloud_review"]
            if monthly and monthly.invoice:
                from .full_history import compare_invoice
                try:
                    gap = compare_invoice(monthly.summary, monthly.invoice)
                except ValueError:
                    context["invoice_hold"] = True
                else:
                    if gap != "0":
                        context["invoice_gap"] = gap
    context.update(
        spotlight=followup.spotlight(items) if landing else None,
        pending_count=sum(not item["closed"] for item in items),
        preflight_rules=preflight.RULES,
        preflight_nonce=secrets.token_urlsafe(24) if owner and not paused else None,
        source_checks=[item for item in imports if item.repairable],
        comparison_days=(history[0].end - history[0].start).days + 1 if history else None,
        export_blocked=not governance.may_export(member),
        review_due=owner and member.workspace.review_due and member.workspace.review_due <= timezone.now().date(),
        investigations=items,
        paused=paused, recurring=True, third=member.workspace.name != "Birch Works",
        periods=data, result=finance.review(*data, include_match=True) if data else None,
        earlier=selected[0] if len(selected) == 2 else None,
        later=selected[-1] if selected else None,
        report_url=f"/report/?revisions={_revision_ids(selected)}",
        error=error, brief_url=(f"/period/{pk}/brief/" if pk else
                                f"/brief/?revisions={_revision_ids(selected)}"),
        token=_issue(request, member, "preview", str(uuid4())) if owner else "",
        imports=imports,
    )
    if len(data) == 2:
        context["weekdays"] = weekday.subtotals(data, context["result"])
    # Keep the independent statement workflow one disclosure away only when
    # nothing waiting for action would be pushed out of sight.
    context["separate_bills"] = bool(context.get("day") and not (
        paused or context.get("cloud_review") or context["review_due"] or
        context["pending_count"] or context["source_checks"] or error or
        any(job.state in jobs.ACTIVE or job.state in ("held", "failed", "duplicate") for job in imports)
    ))
    context["jump_nonce"] = context["preflight_nonce"] or (secrets.token_urlsafe(24) if context.get("day") else None)
    ops.audit(member, "review.read")
    response = render(request, "workspace.html", context, status=status)
    if context["jump_nonce"]:
        response.progress_nonce = context["jump_nonce"]
    return response


@login_required
@require_GET
def workspace(request, pk=None):
    if pk is None and not request.session.get("workspace"):
        return redirect("/choose/")
    member = store.member(request.user, request.session)
    try:
        return show(request, member, pk)
    except store.Conflict:
        return render(request, "changed.html", _context(member, []), status=409)


@login_required
@require_GET
@transaction.atomic
def brief(request, pk=None, printable=False):
    member = store.member(request.user, request.session)
    from .models import Workspace
    Workspace.objects.select_for_update().get(pk=member.workspace_id)
    if not governance.may_export(member):
        raise PermissionDenied
    history = store.history(member)
    if not history:
        raise Http404
    try:
        if pk is None:
            if len(request.GET.getlist("revisions")) != 1:
                raise store.Conflict
            selected = periods.resolve(history, request.GET["revisions"].split(","))
        else:
            selected = periods.select(history, request.GET, pk)
            if "revisions" in request.GET and request.GET.getlist("revisions") != [str(pk)]:
                raise store.Conflict
    except store.Conflict:
        return render(request, "changed.html", _context(member, []), status=409)
    result = finance.review(*(row.data for row in selected), include_match=True)
    dates = "-".join(row.data["start"] for row in selected)
    body = render_brief(selected, result)
    # The engine supplies a match only for a unique source row on each side.
    # Keep the private alias and workspace out of both handoff formats.
    if match := result.get("match"):
        currency = selected[-1].data["currency"]
        body += "\nProvider 1 · matched days only\n"
        for index, row in enumerate(match["rows"], 1):
            body += f"Export {index} · {row['date']} · row {row['number']} · {currency} {row['amount']}\n"
        body += f"Change on these two dates · {currency} {match['change']}\n"
        body += weekday.brief(weekday.subtotals([r.data for r in selected], result), currency)
    ops.audit(member, "brief.exported")
    if printable:
        # Use the same resolved revision set and export permission as the text file.
        # Never render identity, workspace, aliases, private notes or unrelated forecasts.
        return render(request, "statement.html", {
            "bills": selected, "current": selected[-1], "result": result, "audit_text": body,
            "download": f"/brief/?revisions={_revision_ids(selected)}",
            "return_url": (f"/?earlier={selected[0].pk}&later={selected[1].pk}" if len(selected) == 2
                           else f"/period/{selected[0].pk}/"),
        })
    return HttpResponse(body, content_type="text/plain; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="review-{dates}.txt"'})


@login_required
@require_http_methods(["GET", "POST"])
def delete(request):
    member = _owner(request)
    if request.method == "GET":
        with transaction.atomic():
            member.workspace = store._workspace(member, write=True)
            context = _context(member, store.history(member))
            reviewed = retention.closure_state(member.workspace)
            context.update(token=_issue(request, member, "delete", reviewed), recurring=True,
                           inventory=retention.inventory(member.workspace))
        return render(request, "delete.html", context)
    if request.POST.getlist("confirm") != ["yes"]:
        return show(request, member, error="Deletion was not confirmed.", status=422)
    try:
        generation, reviewed = _read(request, member, "delete")
        if not isinstance(reviewed, str) or len(request.POST.getlist("token")) != 1:
            raise store.Conflict
        retention.erase(member, generation, reviewed=reviewed)
    except store.Conflict:
        return render(request, "changed.html", dict(_context(member, []), expired_delete=True), status=409)
    except (DatabaseError, RuntimeError, sqlite3.Error, OSError):
        ops.observe("purge_failed")
        try:
            ops.audit(member, "purge.failed")
        except DatabaseError:
            pass  # The separate aggregate counter remains available during a DB outage.
        return render(request, "purge_error.html", _context(member, []), status=503)
    ops.observe("purge_complete")
    messages.success(request, "Billing history, evidence and pending imports deleted. Budget monitoring stopped. Accounts, access settings and activity history remain.")
    return redirect("/")


@login_required
@require_GET
def third(request):
    store.member(request.user, request.session)
    path = settings.ROOT / "examples/pilot/aster-third.csv"
    return FileResponse(path.open("rb"), as_attachment=True, filename=path.name)
