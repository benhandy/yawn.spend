"""Read one authorized account at a time. No cross-account financial arithmetic."""
from datetime import date
from fractions import Fraction

from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404
from django.utils import timezone

from pilot import store
from . import close_review, forecast_evidence, ingest, monitor, watch
from .agent_math import number
from .full_history import compare_invoice
from .models import CostReview, Membership, Workspace
from .watch_math import _usd


def _latest(seat):
    # Bounded by supported providers, independent of the number of revisions.
    return (CostReview.objects.filter(watch_id=seat.workspace_id).defer("pages")
            .order_by("provider", "-month", "-pk").distinct("provider"))


def bill_target(seat, key):
    Workspace.objects.select_for_update().get(pk=seat.workspace_id)
    store._workspace(seat)
    if key not in _latest(seat).values_list("pk", flat=True):
        raise Http404
    return f"/budget/full/?review={key}"


def _invoice(saved):
    prefix = f"{saved.provider} · {saved.month:%b %Y}"
    if not saved.invoice:
        return prefix + " · Invoice not linked"
    try:
        delta = compare_invoice(saved.summary, saved.invoice)
    except ValueError:
        return prefix + " · Check invoice"
    return prefix + " · Invoice gap" if Fraction(delta) else ""


def _position(state, source, now, owner):
    policy = state["policy"]
    if not policy:
        return 6, "No active budget", "", ""
    coverage, warning, _ = monitor.signals(state, source, now, owner)
    label = coverage["label"]
    rank = 2
    detail = ""
    rows = state["rows"]
    difference = sum(Fraction(value) for _, value in rows) - Fraction(policy["limit"])
    known = difference > 0
    if known:
        amount = _usd(difference) if policy["kind"] == "USD" else number(difference, 6) + " credits"
        label = amount + " over · recorded"
        rank = 0
    if warning or not (coverage["current"] or coverage["status"] == "closed"):
        if known:
            detail = coverage["label"] if not coverage["current"] else "Review overdue"
        else:
            label = "Check monitoring" if warning and coverage["current"] else coverage["label"]
            if coverage["lag"]:
                detail = f"{coverage['lag']} missing UTC day" + ("s" if coverage["lag"] != 1 else "")
    elif not known:
        result = state["result"]
        d = forecast_evidence.decision(policy, result)
        if coverage["status"] == "closed":
            rank, label = 4, "Cycle covered"
        elif d:
            rank = 1 if d["state"] in ("over", "shortfall", "split") else 5
            if d["distinct"]:
                label, detail = d["title"], f"{d['label']} · {d['selected']} / Recent pace · {d['recent']}"
            else:
                label = "Projected · " + d["selected"]
            if rank == 5 and d["state"] != "fits":
                rank, detail = 3, d["title"] + (" " + detail if detail else "")
            if result.get("reached"):
                rank = min(rank, 3)
                detail = f"{policy['threshold']}% threshold reached. " + detail
        else:
            label = result["headline"]
            rank = 3 if result.get("reached") else 5
    return rank, label, detail, coverage["cutoff"]


@transaction.atomic
def overview(memberships, page):
    """Bound work and take locks in workspace order, before entering each RLS scope."""
    now = timezone.now()
    batch = Paginator(memberships.order_by("workspace_id"), 24).get_page(page)
    ids = [seat.workspace_id for seat in batch]
    if not ids:
        return dict(memberships=[], batch=batch)
    list(Workspace.objects.filter(pk__in=ids).order_by("pk").select_for_update().values_list("pk", flat=True))
    # Re-evaluate the user restriction after waiting. Never expose stale seat metadata.
    active = memberships.filter(workspace_id__in=ids, role__in=("owner", "reviewer"),
                                user__is_active=True).order_by("workspace_id")
    items = []
    for seat in active:
        state = watch.read(seat, history_limit=1)
        source = ingest.read(seat, now=now)
        rank, label, detail, through = _position(state, source, now, seat.role == "owner")
        policy = state["policy"]
        due = state.get("followup") if state.get("note") else ""
        late = bool(due and date.fromisoformat(due) <= now.date())
        invoice = [(review.pk, issue) for review in _latest(seat) if (issue := _invoice(review))]
        service = close_review.exception(seat, state, source, now)
        if service and rank == 4:
            label = "Review the bill"
        attention = rank <= 3 or late or bool(invoice or service)
        items.append(dict(pk=seat.pk, role=seat.role, workspace=seat.workspace,
                          workspace_id=seat.workspace_id, scope=policy.get("scope"), unit=policy.get("kind"),
                          end=policy.get("end"), through=through, simulated=policy.get("synthetic"),
                          label=label, detail=detail, due=due if late else "", invoice=invoice, service=service,
                          priority=min(rank, 3) if attention else rank, attention=attention))
    items.sort(key=lambda item: item["priority"])
    return dict(memberships=items, attention=sum(item["attention"] for item in items), batch=batch)
