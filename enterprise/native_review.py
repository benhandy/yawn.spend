"""Signed, short-lived cost previews. Only accepted evidence enters budget history."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from pilot import store
from pilot.views import _context, _issue, _read
from . import native_cost, ops, parser, watch, watch_input
from .models import BudgetEvent, UsageSource, Workspace


def prior_report(workspace):
    event = BudgetEvent.objects.filter(workspace=workspace, action="import").order_by("-pk").first()
    return event.snapshot.get("cost_report") if event else None


def inspect(report, state, previous, today):
    policy = state["policy"]
    if report["through"] >= str(today):
        raise ValueError("The last UTC day has not closed. Request a report through yesterday or earlier.")
    if policy and (policy.get("synthetic") or policy["paused"] or policy["kind"] != "USD" or
                   [policy[k] for k in ("scope", "start", "end")] !=
                   [report[k] for k in ("label", "start", "end")]):
        raise ValueError("This account, service or month differs from the active USD budget. "
                         "Check the export filters or archive the prior cycle first.")
    old = state["rows"]
    if old and not state.get("native"):
        raise ValueError("Keep this cycle’s original daily source. Start a new cycle for native costs.")
    if not old:
        return dict(returning=bool(previous and native_cost.returning(previous, report)))
    if not previous or previous["digest"] != state["native"] or any(
            previous[k] != report[k] for k in ("profile", "schema", "rule")):
        raise ValueError("The export layout changed. Request the same columns and cost basis.")
    if report["through"] < previous["through"]:
        raise ValueError("Include all previously accepted days.")
    if previous["digest"] == report["digest"]:
        raise ValueError("This exact file is already saved. No new revision is needed.")
    diffs = [(day, before, after) for (day, before), (_, after) in zip(old, report["rows"]) if before != after]
    prior_lines = [line for line in report["lines"] if line["start"][:10] <= previous["through"]]
    return dict(changes=diffs, added=len(report["rows"])-len(old),
                correction=bool(diffs or previous["lines"] != prior_lines or len(old) == len(report["rows"])))


def accept(seat, state, report, post, now):
    if post.get("complete") != "yes":
        raise ValueError("Check coverage and billing scope before saving.")
    version = state["version"]
    if not state["policy"]:
        form = watch_input.Policy(dict(scope=report["label"], start=report["start"], end=report["end"],
                                      limit=post.get("limit"), kind="USD", threshold=90, interval=60,
                                      freshness=0, lead_days=3, agree=post["complete"]))
        if not form.is_valid():
            raise ValueError("Enter a positive approved USD budget with at most two decimal places.")
        terms = dict(form.values(), paused=False, synthetic=False)
        version = watch.change(seat, version, "save", terms, now=now)["version"]
    watch.change(seat, version, "import", dict(rows=report["rows"], cost_report=report,
                 corrected=post.get("corrected") == "yes"), now=now)


@login_required
@require_http_methods(["GET", "POST"])
def review(request):
    member = store.member(request.user, request.session)
    if member.role != "owner":
        raise PermissionDenied
    report = None
    error = ""
    if request.method == "POST":
        try:
            if any(len(v) != 1 for _, v in request.POST.lists()):
                raise store.Conflict
            _, (seat_id, version, report) = _read(request, member, "native")
            if seat_id != member.pk:
                raise store.Conflict
            saving = report is not None
            if not saving:
                upload = request.FILES.get("cost")
                if not upload or not upload.name.lower().endswith(".csv"):
                    raise ValueError("Select the original uncompressed cost CSV.")
                if ops.paused():
                    raise ValueError("Imports are paused.")
                if getattr(settings, "SHARED_REHEARSAL", False):
                    from . import entitlements, shared
                    if not shared.admit("preview", upload.size, entitlements.limit("MB_PER_MINUTE") * 1_000_000):
                        raise ValueError("Try again in a minute. The preview service is busy.")
                report = parser.cost(upload.read())
        except store.Conflict:
            return render(request, "changed.html", _context(member, []), status=409)
        except ValueError as exc:
            error = str(exc)
        except RuntimeError:
            error = "The cost reader is unavailable. Retry with the original export."
    with transaction.atomic():
        Workspace.objects.select_for_update().get(pk=member.workspace_id)
        seat = store.member(request.user, request.session)
        seat.workspace = store._workspace(seat, write=True)
        state = watch.read(seat, history_limit=1)
        ctx = _context(seat, [])
        if getattr(settings, "DEMO_MODE", False):
            from . import demo
            ctx["cedar"] = demo.cedar(seat)
        now = timezone.now()
        if report and not error:
            try:
                if (seat.pk != seat_id or version != state["version"] or
                        _read(request, seat, "native")[1][0] != seat.pk):
                    raise store.Conflict
                if ops.paused() or UsageSource.objects.filter(workspace=seat.workspace).exists():
                    raise ValueError("Resume imports and disconnect scheduled delivery before switching sources.")
                ctx.update(inspect(report, state, prior_report(seat.workspace), now.date()))
                ctx["report"] = report
                if saving:
                    if ctx.get("correction") and request.POST.get("corrected") != "yes":
                        raise ValueError("Check the corrected source before replacing the accepted evidence.")
                    with transaction.atomic():
                        accept(seat, state, report, request.POST, now)
                    return redirect("/budget/")
            except store.Conflict:
                return render(request, "changed.html", ctx, status=409)
            except ValueError as exc:
                error = str(exc)
        ctx.update(policy=state["policy"], error=error,
                   token=_issue(request, seat, "native", [seat.pk, state["version"], ctx.get("report")]))
        return render(request, "native.html", ctx, status=422 if error else 200)
