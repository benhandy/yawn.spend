"""Owner-operated local pilot. No billing client, network calls or external accounts."""
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from evidence.ingest import money, display
from pilot import finance, store
from pilot.views import _context, _issue, _owner, _read
from . import jobs, ops
from .models import Membership

STAGES = {"new": "Ready to rehearse", "running": "Review in progress",
          "decision": "Continuation decision", "closed": "Rehearsal closed"}
ACTIONS = {"new": ("start",), "running": ("review", "cancel"),
           "decision": ("renew", "close", "cancel"), "closed": ("restart",)}
PLANS = {"manual": "File reviews", "fixture": "File reviews and fictional feed"}
SAMPLES = ("first", "second", "third")


def feed_item(history):
    """Offer the next verified fixture only within the exact demonstration series."""
    if len(history) >= len(SAMPLES):
        return None
    folder = settings.ROOT / "evaluation/returning"
    for label, revision in zip(SAMPLES, reversed(history)):
        if revision.data != finance.parse((folder / f"{label}.csv").read_bytes(), "csv"):
            return None
    return (folder / f"{SAMPLES[len(history)]}.csv").read_bytes()


def transition(state, action, plan, history, confirmed):
    if action not in ACTIONS[state["stage"]]:
        raise store.Conflict
    if action in ("start", "restart", "renew"):
        if plan not in PLANS:
            raise finance.Hold("Select a local rehearsal plan.")
        # A renewed cycle must contain two new accepted dates. No prior uploads
        # are billed and a correction never creates a second unit.
        if action == "renew" and state.get("pair") != [r.pk for r in history[:2]]:
            raise finance.Hold("The reviewed pair changed. Close and restart after checking current evidence.")
        return dict(plan=plan, stage="running", round=state.get("round", 0) + 1,
                    after=history[0].end.isoformat() if history and action != "start" else "")
    if action == "review":
        if len(history) < 2 or history[1].data["start"] <= state["after"] or not confirmed:
            raise finance.Hold("Review two current periods in this round and confirm the fictional handoff.")
        return dict(state, stage="decision", pair=[r.pk for r in history[:2]])
    return dict(stage="closed", round=state["round"], reason=action)


def draft(workspace, history, price):
    if workspace.pilot.get("stage") != "decision" or workspace.pilot.get("pair") != [r.pk for r in history[:2]]:
        raise store.Conflict
    try:
        amount = money(price)
    except ValueError:
        raise finance.Hold("Use a fictional per-review amount with up to 12 decimal places.") from None
    unit = history[0].data["currency"]
    lines = ["LOCAL SIMULATION · NO PAYMENT DUE", "Two-period invoice worksheet",
             f"Workspace {workspace.pk} · Round {workspace.pilot['round']}"]
    for item in reversed(history[:2]):
        lines.append(f"{item.start} to {item.end} · Revision {item.version} · {unit} {display(amount)}")
    lines.extend([f"Illustrative subtotal · {unit} {display(2 * amount)}",
                  "No taxes calculated. No invoice issued. No charge or renewal authorized."])
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="simulation.txt"'})


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def programme(request):
    member = _owner(request)
    workspace = store._workspace(member, write=True)
    history = store.history(member)
    state = workspace.pilot or {"stage": "new"}
    version = state.get("version", 0)
    context = _context(member, [])
    try:
        if request.method == "POST":
            generation, posted = _read(request, member, "programme")
            if generation != workspace.generation or posted != version or len(request.POST.getlist("action")) != 1:
                raise store.Conflict
            action = request.POST["action"]
            if action == "draft":
                return draft(workspace, history, request.POST.get("price", ""))
            updated = transition(state, action, request.POST.get("plan"), history,
                                 request.POST.getlist("confirmed") == ["yes"])
            workspace.pilot = dict(updated, version=version + 1)
            workspace.save(update_fields=["pilot"])
            ops.audit(member, "pilot." + action)
            return redirect("/pilot/")
    except store.Conflict:
        return render(request, "changed.html", context, status=409)
    except finance.Hold as error:
        context["error"] = str(error)
    active = state["stage"] == "running"
    offered = active and state["plan"] == "fixture" and feed_item(history)
    context.update(state=state, title=STAGES[state["stage"]], plans=PLANS, plan=PLANS.get(state.get("plan")),
                   current=history[:2], count=len(history),
                   ready=active and len(history) >= 2 and history[1].data["start"] > state["after"],
                   unchanged=state.get("pair") == [r.pk for r in history[:2]],
                   readers=Membership.objects.filter(workspace=workspace, role="reviewer", user__is_active=True).count(),
                   next_file=finance.parse(offered, "csv") if offered else None,
                   refresh=_issue(request, member, "fixture", [version, str(uuid4())]),
                   token=_issue(request, member, "programme", version))
    return render(request, "programme.html", context, status=422 if context.get("error") else 200)


@login_required
@require_POST
@transaction.atomic
def refresh(request):
    member = _owner(request)
    workspace = store._workspace(member, write=True)
    state = workspace.pilot
    try:
        generation, (version, key) = _read(request, member, "fixture")
        if (state.get("stage") != "running" or state.get("plan") != "fixture"
                or state["version"] != version or request.POST.getlist("consent") != ["yes"]):
            raise store.Conflict
        raw = feed_item(store.history(member))
        if not raw:
            raise store.Conflict
        job = jobs.enqueue(member, generation, raw, "csv", request_id=key)
    except store.Conflict:
        return render(request, "changed.html", _context(member, []), status=409)
    except finance.Hold as error:
        return render(request, "changed.html", dict(_context(member, []), error=str(error)), status=422)
    return redirect(f"/imports/{job.pk}/")
