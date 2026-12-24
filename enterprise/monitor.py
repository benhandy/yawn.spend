"""One owner-managed watch per workspace. Every write and export binds to a review."""
from datetime import date, datetime, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from pilot import store
from pilot.views import _context, _issue, _read
from . import freshness, governance, ingest, intervention, ops, pace_review, watch, watch_delay, watch_input, watch_report
from .models import Workspace


def health(state, now):
    if not state.get("due"):
        return ""
    if state.get("error"):
        return "The last check failed. Review the evidence and run another check."
    if now > datetime.fromisoformat(state["due"]) + timedelta(minutes=1):
        return "Scheduled check overdue. Confirm the worker is running. The figures below are historical."
    if state.get("checked") and datetime.fromisoformat(state["checked"]).date() < now.date():
        return "A new UTC day has started. Check again before relying on the previous estimate."
    return ""


def mutation(request, state, action, today, context):
    data, policy = request.POST, state.get("policy")
    if action == "example" and not policy:
        return "save", watch_input.sample_policy(today)
    if action == "save":
        form = context["form"] = watch_input.Policy(data)
        context["editing"] = True
        if not form.is_valid():
            raise ValueError("Check the highlighted budget terms.")
        return action, form.values() | dict(paused=bool(policy and policy["paused"]),
                                            synthetic=bool(policy and policy.get("synthetic")))
    if not policy:
        raise ValueError("Create a budget first.")
    if action == "import":
        if ops.paused():
            raise ValueError("Imports are temporarily paused.")
        if data.get("complete") != "yes" or len(request.FILES.getlist("daily")) != 1:
            raise ValueError("Choose one CSV and confirm complete daily coverage.")
        rows = watch_input.snapshot(request.FILES["daily"], policy)
        return action, dict(rows=rows, corrected=data.get("corrected") == "yes")
    if action == "note":
        note = data.get("note", "").strip()
        if not note or len(note) > 300 or not note.isprintable():
            raise ValueError("Use a single line of up to 300 characters for the investigation.")
        return action, {"note": note, "followup": data.get("followup", ""),
                        "decision": data.get("decision", "investigate")}
    if action == "archive" and data.get("confirm") != "yes":
        raise ValueError("Confirm the end of monitoring for this cycle.")
    if action not in {"run", "pause", "resume", "ack", "archive"}:
        raise ValueError("Choose an available action.")
    return action, {}


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def budget(request):
    seat = store.member(request.user, request.session)
    Workspace.objects.select_for_update().get(pk=seat.workspace_id)
    seat = store.member(request.user, request.session)
    seat.workspace = store._workspace(seat)
    state = watch.read(seat)
    now = timezone.now()
    policy = state.get("policy")
    context = _context(seat, [])
    source = ingest.read(seat)
    coverage = freshness.describe(state, source, now)
    warning = source["warning"] or health(state, now)
    if coverage["status"] == "clock":
        warning = coverage["action"]
    context.update(source=source, coverage=coverage, state=state, policy=policy,
                   result=state.get("result"), warning=warning,
                   form=watch_input.Policy(initial=policy), can_export=governance.may_export(seat))
    if getattr(settings, "DEMO_MODE", False):
        from . import demo
        if demo.cedar(seat):
            prior = demo.practice_terms(now.date(), True)
            current = demo.practice_terms(now.date(), False)
            if not policy:
                context["practice"] = "current" if request.GET.get("cycle") == "current" or (
                    state.get("archived") and "cycle" not in request.GET) else "close"
                context["form"] = watch_input.Policy(initial=prior if context["practice"] == "close" else current)
            elif not source["connected"] and not policy["paused"]:
                for name, terms in [("close", prior), ("current", current)]:
                    if all(policy[k] == terms[k] for k in ("start", "end", "kind", "scope", "limit")):
                        context["practice"] = name
    if source.get("pending"):
        accepted = dict(state["rows"])
        context["changes"] = [(day, accepted.get(day, "—"), value) for day, value in source["pending"]
                              if accepted.get(day) != value]
    version = [seat.pk, state["version"], source["version"]]
    status = 200
    if request.method == "POST":
        action = request.POST.get("action")
        if action not in {"export", "compare"} and seat.role != "owner":
            raise PermissionDenied
        try:
            if (any(len(v) != 1 for _, v in request.POST.lists()) or
                    _read(request, seat, "budget")[1] != version):
                raise store.Conflict
            if action and action.startswith("source-"):
                ingest.change(seat, state["version"], source["version"], action[7:], request.POST)
                return redirect("/budget/#source")
            if action == "ack" and warning:
                raise ValueError("Resolve the check or source issue before acknowledging.")
            if action == "export" and policy:
                if not context["can_export"]:
                    raise PermissionDenied
                if context["warning"]:
                    raise ValueError("Refresh the monitoring check before exporting.")
                ops.audit(seat, "monitor.export")
                return HttpResponse(watch_report.brief(state, coverage), content_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="budget-{state["version"]}.txt"'})
            if action == "compare" and policy:
                if context["warning"]:
                    raise ValueError("Refresh the monitoring check before comparing scenarios.")
                target = request.POST.get("target")
                context.update(alternative=watch_delay.compare(policy, state["rows"], now.date(), target),
                               target=target)
            else:
                command, payload = mutation(request, state, action, now.date(), context)
                watch.change(seat, state["version"], command, payload)
                messages.success(request, "Budget review updated." if action != "run" else "Check completed.")
                return redirect("/budget/")
        except store.Conflict:
            context["error"] = "This review changed or expired. Check the latest figures and try again."
            status = 409
        except ValueError as error:
            context["error"] = str(error)
            status = 422
    for event in state["history"]:
        event["stage"] = watch_report.stage(event)
    context["stage"] = watch_report.stage(state)
    context["followup_due"] = bool(state.get("followup") and state["followup"] <= str(now.date()))
    context["token"] = _issue(request, seat, "budget", version)
    if policy:
        previous_end = str(date.fromisoformat(policy["start"]) - timedelta(days=1)) if policy["start"] != "0001-01-01" else ""
        for event in state["history"]:
            terms = event.get("policy") or {}
            if terms.get("end") == previous_end and all(
                    terms.get(key) == policy[key] for key in ("scope", "kind", "synthetic")):
                if event["result"]["status"] == "closed":
                    context["previous_close"] = event
                break
        context["variance"] = watch_report.variance(state)
        if not warning:
            context["pace_review"] = pace_review.explain(state, coverage)
        context["response"] = intervention.describe(policy, state["result"], now.date())
        context["chart"] = watch_report.plot(policy, state["rows"], state["result"])
        context["show_target"] = (policy["kind"] == "USD" and len(state["rows"]) >= 7
            and state["rows"][-1][0] == str(now.date()-timedelta(days=1))
            and (date.fromisoformat(policy["end"])-now.date()).days >= 7 and state["result"].get("pace"))
    return render(request, "budget.html", context, status=status)
