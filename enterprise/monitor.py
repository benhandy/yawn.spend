"""One owner-managed watch per workspace. Every write and export binds to a review."""
from datetime import date, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from shlex import quote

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
from . import daily_review, outbox, review_signal, workload
from . import forecast_change, notifications, forecast_evidence, freshness, governance, ingest, intervention, issued, ops, pace_review, review_context, watch, watch_delay, watch_input, watch_report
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


def signals(state, source, now, owner):
    """Use the same accepted coverage and exception priority on both screens."""
    coverage = freshness.describe(state, source, now)
    warning = source["warning"] or health(state, now)
    status = coverage["status"]
    if status == "clock" or (
            source["connected"] and status in {"paused", "overdue", "retry", "stale"}):
        warning = coverage["action"]
    if not source["connected"]:
        return coverage, warning, None

    target, action = "source", "Check source"
    if status == "review" and owner:
        coverage["action"] = "Check the proposed days against the original export."
        target, action = "source-review", "Review changes"
    elif status in ("clock", "overdue") or state["policy"].get("paused"):
        target, action = "monitoring", "Check monitoring"
    elif status == "held" and owner:
        action = "Revisit decision" if source.get("rejected") else "Fix export"
    elif status in ("stale", "delayed", "waiting") and owner:
        action = "Check delivery"
    elif not owner:
        action = "View source status"
    if not owner and status in ("held", "stale", "delayed", "retry", "overdue", "paused"):
        coverage["action"] = "Ask the owner to check the scheduled export."

    # Successful rereads are routine. They cannot advance the accepted cutoff
    # or resolve a separate budget warning.
    exception = status not in ("current", "closed") or bool(warning)
    feed = dict(exception=exception, label=coverage["label"], action=action, target=target,
                cutoff=coverage["cutoff"], lag=coverage["lag"], due=source.get("due"))
    accepted = date.fromisoformat(coverage["cutoff"]) if coverage["cutoff"] else None
    policy = state["policy"]
    if not accepted or accepted < date.fromisoformat(policy["end"]):
        feed["next_day"] = str(accepted + timedelta(days=1)) if accepted else policy["start"]
    feed.update(checked=source.get("checked"), accepted=coverage["accepted"],
                folder=source.get("kind") == "days")
    return coverage, warning, feed


def _manual_file(upload, policy):
    # A manual fingerprint is never authorization to write over a watched source.
    rows = watch_input.snapshot(upload, policy)
    upload.seek(0)
    return dict(rows=rows, file_digest=sha256(upload.read()).hexdigest())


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
    if action in ("plan", "unplan"):
        context["planning"] = True
        if context["warning"]:
            raise ValueError("Refresh the monitoring check before changing scheduled spending.")
        return action, dict(day=data.get("day"), amount=data.get("amount"), type=data.get("type"),
                            label=data.get("label", "").strip(), confirm=data.get("plan_confirm") == "yes",
                            replace=data.get("replace") == "yes")
    if action in ("workload", "withdraw"):
        context["editing_work"] = True
        return action, dict(reference=data.get("reference", "").strip(), status=data.get("status"),
                            day=data.get("day"), amount=data.get("amount"), next=data.get("next", ""),
                            line=data.get("line"), confirm=data.get("confirm") == "yes",
                            replace=data.get("replace") == "yes")
    if action == "import":
        if ops.paused():
            raise ValueError("Imports are temporarily paused.")
        if data.get("complete") != "yes" or len(request.FILES.getlist("daily")) != 1:
            raise ValueError("Choose one CSV and confirm complete daily coverage.")
        return action, dict(_manual_file(request.FILES["daily"], policy), corrected=data.get("corrected") == "yes")
    if action == "note":
        note = data.get("note", "").strip()
        if not note or len(note) > 300 or not note.isprintable():
            raise ValueError("Use a single line of up to 300 characters for the investigation.")
        return action, {"note": note, **{k: data[k] for k in ("followup", "decision") if k in data}}
    if action == "archive" and data.get("confirm") != "yes":
        raise ValueError("Confirm the end of monitoring for this cycle.")
    if action not in {"run", "pause", "resume", "ack", "archive"}:
        raise ValueError("Choose an available action.")
    return action, {}


@transaction.atomic
def start_daily(request, seat, state, context, now):
    """Accept the first CSV and its policy together, or keep the workspace unchanged."""
    if state["policy"] or ops.paused():
        raise ValueError("Start with an empty budget while imports are enabled.")
    _, policy = mutation(request, state, "save", now.date(), context)
    if (request.POST.get("complete") != "yes" or set(request.FILES) != {"daily"}
            or len(request.FILES.getlist("daily")) != 1):
        raise ValueError("Choose one daily CSV and confirm the full period through the last recorded day.")
    evidence = _manual_file(request.FILES["daily"], policy)
    saved = watch.change(seat, state["version"], "save", policy, now=now)
    watch.change(seat, saved["version"], "import", evidence, now=now)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def budget(request):
    seat = store.member(request.user, request.session)
    Workspace.objects.select_for_update().get(pk=seat.workspace_id)
    seat = store.member(request.user, request.session)
    seat.workspace = store._workspace(seat)
    state = watch.read(seat, include_issued=True)
    now = timezone.now()
    policy = state.get("policy")
    context = _context(seat, [])
    source = ingest.read(seat, now=now)
    coverage, warning, feed = signals(state, source, now, context["owner"])
    if policy:
        context["copies"] = notifications.read(seat)
    context.update(recorded_through=state["rows"][-1][0] if state.get("rows") else "",
                   source=source, coverage=coverage, feed=feed, state=state, policy=policy,
                   historical=bool(warning or coverage["status"] not in ("current", "closed")),
                   result=state.get("result"), warning=warning,
                   form=watch_input.Policy(initial=policy), can_export=governance.may_export(seat))
    if getattr(settings, "DEMO_MODE", False):
        from . import demo
        if request.GET.get("batch") == "1" and not policy and demo.aster_budget(seat):
            context["batch_practice"] = True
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
    if state.get("native"):
        from .native_review import prior_report
        context["cost_report"] = prior_report(seat.workspace)
    if source.get("history"):
        context["exceptions"] = freshness.file_exceptions(source["history"])
        context["publish_path"] = quote(source["path"])
    if source.get("pending"):
        accepted = dict(state["rows"])
        context["added"] = len(source["pending"]) - len(accepted)
        context["revised"] = sum(day in accepted and accepted[day] != value
                                 for day, value in source["pending"])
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
            if policy and action and action.startswith("delivery-"):
                notifications.change(seat, action[9:], request.POST.get("preference"), now)
                return redirect("/budget/#copies")
            if action == "start-daily":
                start_daily(request, seat, state, context, now)
                return redirect("/")
            if action == "batch-example" and context.get("batch_practice"):
                demo.batch_example(seat, state, now)
                return redirect("/budget/")
            if action and action.startswith("source-"):
                result = ingest.change(seat, state["version"], source["version"], action[7:], request.POST)
                if action == "source-key":
                    return HttpResponse(result["key"] + "\n", content_type="application/octet-stream",
                        headers={"Content-Disposition": 'attachment; filename="publisher.key"',
                                 "Cache-Control": "private, no-store"})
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
                               target=target, target_start=now.date(), later_start=now.date()+timedelta(days=7))
            else:
                command, payload = mutation(request, state, action, now.date(), context)
                watch.change(seat, state["version"], command, payload)
                messages.success(request, "Budget review updated." if action != "run" else "Check completed.")
                if action in ("workload", "withdraw"):
                    return redirect("/budget/#budget-summary")
                return redirect("/budget/#plans" if action in ("plan", "unplan") else "/budget/")
        except store.Conflict:
            context["error"] = "This review changed or expired. Check the latest figures and try again."
            if action == "source-refresh" and source["connected"]:
                context["error"] = "This review changed or expired. No new read was requested. Check the current source before reading again."
                context["check_source"] = True
            status = 409
        except ValueError as error:
            if action == "start-daily" and not policy:
                context["daily_retry"] = True
            context["error"] = str(error)
            status = 422
    if context["owner"]:
        groups = outbox.threads(state["history"])
        context.update(outbox=groups, notice_count=sum(map(len, groups)))
    for event in state["history"]:
        event["stage"] = watch_report.stage(event)
    context["stage"] = watch_report.stage(state)
    context["followup_due"] = bool(state.get("followup") and state["followup"] <= str(now.date()))
    context["token"] = _issue(request, seat, "budget", version)
    if policy:
        if not warning:
            context["since"] = review_context.since_decision(state, coverage)
            context["guidance"] = review_signal.guidance(state, coverage)
        context["milestones"] = list(review_signal.changes(state["history"], context["owner"]))[:6]
        context["previous_close"] = review_context.adjacent_close(state)
        context["correction"] = review_context.correction_review(state)
        context["issued_review"] = issued.describe(state.get("issued"))
        context["today"] = str(now.date())
        earliest = max(policy["start"], str(now.date() + timedelta(days=1)))
        context["earliest_plan"] = earliest
        context["can_plan"] = (context["owner"] and not warning and not policy["paused"]
                               and not ops.paused() and earliest <= policy["end"])
        context["variance"] = watch_report.variance(state)
        if not warning and coverage["current"] and workload.current(policy, state["rows"], state["result"], now.date()):
            context["batch"] = state.get("what_if")
            if context["owner"] and not ops.paused():
                context["batch_days"] = list(reversed(state["rows"][-7:]))
                context["batch_lines"] = workload.native_choices(context.get("cost_report"), state["rows"])
        if not warning:
            context["forecast_evidence"] = forecast_evidence.describe(state, coverage)
            context["decision"] = context["forecast_evidence"].get("decision")
            if context["decision"]:
                context["movement"] = forecast_change.compare(state, coverage)
                if state["result"].get("planned"):
                    context["upcoming"] = sorted(day for day in policy["plans"] if day > coverage["cutoff"])
                context["pace_days"] = min(len(state["rows"]), 7)
                context["remaining_days"] = (date.fromisoformat(policy["end"]) - date.fromisoformat(coverage["cutoff"])).days
            context["pace_review"] = pace_review.explain(state, coverage)
        context["response"] = intervention.describe(policy, state["result"], now.date())
        if context.get("decision") and context["response"]["deadline"] and coverage["current"]:
            context["window"] = intervention.window(state, now.date(), context["response"])
        context["chart"] = watch_report.plot(policy, state["rows"], state["result"])
        context["show_target"] = daily_review.available_target(policy, state["rows"], state["result"], now.date())
    # Keep holds, pending receipts, corrections and source failures in view.
    context["routine_inbox"] = bool(
        source.get("kind") == "inbox" and source["connected"] and source.get("success")
        and source.get("status") == "accepted" and not source["pending"]
        and coverage["current"] and not (feed["exception"] or source.get("paused")
        or policy["paused"] or warning or context.get("error"))
    )
    context["jump_nonce"] = token_urlsafe(24)
    response = render(request, "budget.html", context, status=status)
    response.progress_nonce = context["jump_nonce"]
    return response
