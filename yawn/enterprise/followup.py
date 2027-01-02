"""One investigation per later revision. Changes never edit accepted financial data."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from evidence.ingest import money
from pilot import finance, store
from pilot.views import _issue, _read, _context
from . import ops, periods

QUESTIONS = {
    "usage": ("IT", "Compare units consumed with the usage log."),
    "rate": ("Procurement", "Check effective unit rates against the contract."),
    "scope": ("Finance", "Reconcile account coverage and provider aliases."),
}
OUTCOMES = {
    "reviewed": "Source records reviewed",
    "waiting": "Waiting for more evidence",
    "escalate": "Escalated for investigation",
}


def records(history):
    index = {r.pk: r for r in history}
    items = []
    for anchor in history:
        case = anchor.followup
        if not case:
            continue
        prior = index.get(case["prior"])
        target = index.get(case.get("target"))
        latest = history[0] if history[0].start > anchor.end else None
        # Never transfer a decision to another revision, even for the same dates.
        if not prior:
            rank, label = 0, "Original comparison corrected"
        elif case.get("target") and not target:
            rank, label = 1, "Follow-up bill corrected"
        elif target and case["outcome"] == "reviewed":
            rank, label = 5, OUTCOMES["reviewed"]
        elif latest and target != latest:
            rank, label = 2, "Later bill available"
        elif target:
            rank, label = 3, OUTCOMES[case["outcome"]]
        else:
            rank, label = 4, "Waiting for the next bill"
        items.append(dict(anchor=anchor, prior=prior, target=target, latest=latest,
                          rank=rank, label=label, question=QUESTIONS[case["question"]],
                          assessment=OUTCOMES[case["outcome"]] if prior and target else None,
                          closed=rank == 5))
    return sorted(items, key=lambda item: item["rank"])


def spotlight(items):
    """Explain only the first open question. Never infer a missing provider's spend."""
    if not items or items[0]["closed"]:
        return None
    item = items[0]
    anchor, latest = item["anchor"], item["latest"]
    case = anchor.followup
    if not latest or not item["prior"] or (case.get("target") and not item["target"]):
        return item
    driver = movement(anchor, latest, case["provider"])
    threshold = ""
    if case["limit"]:
        delta = money(latest.data["total"], aggregate=True) - money(case["limit"], aggregate=True)
        threshold = "Above" if delta > 0 else "Below" if delta < 0 else "At"
    return dict(item, observed=latest, driver=driver, threshold=threshold)


def movement(anchor, after, name):
    result = finance.review(anchor.data, after.data)
    item = next((d for d in result["drivers"] if d["provider"] == name), None)
    if not item or "Absent" in (item["before"], item["after"]):
        return None
    return item


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def investigate(request, earlier, later):
    member = store.member(request.user, request.session)
    context = _context(member, [])
    owner = context["owner"]
    if request.method == "POST" and not owner:
        raise PermissionDenied
    try:
        if request.method == "POST":
            store._workspace(member, write=True)
        history = store.history(member)
        first, anchor = periods.resolve(history, [str(earlier), str(later)])
        record = anchor.followup
        ids = {r.pk: r for r in history}
        if record and record["prior"] != earlier:
            if record["prior"] in ids:
                if request.method == "POST":
                    raise store.Conflict
                context.update(original=ids[record["prior"]], anchor=anchor, first=first)
                return render(request, "existing.html", context)
            record = {}  # An owner may open a new case against the corrected source.
        subsequent = [r for r in history[::-1] if r.start > anchor.end]
        providers = sorted({row["provider"] for p in (first, anchor) for row in p.data["rows"]})
        binding = [earlier, later]
        if request.method == "POST":
            generation, posted = _read(request, member, "investigation")
            if posted != binding:
                raise store.Conflict
            if not record:
                name = request.POST.get("provider")
                question = request.POST.get("question")
                limit = request.POST.get("limit", "").strip()
                if name not in providers or question not in QUESTIONS:
                    raise store.Conflict
                if limit:
                    try:
                        money(limit, aggregate=True)
                    except ValueError:
                        raise finance.Hold("Use a nonnegative amount in the bill currency with up to 12 decimal places.")
                record = dict(prior=first.pk, provider=name, question=question, limit=limit,
                              opened=timezone.now().date().isoformat())
                action = "investigation.opened"
            else:
                outcome = request.POST.get("outcome")
                target = next((r for r in subsequent if str(r.pk) == request.POST.get("revision")), None)
                if (not target or outcome not in OUTCOMES or
                        (record.get("target") in ids and record.get("outcome") == "reviewed")):
                    raise store.Conflict
                record = dict(record, target=target.pk, outcome=outcome,
                              updated=timezone.now().date().isoformat())
                action = "investigation.updated"
            workspace = store._workspace(member, write=True)
            store._advance(workspace, generation)
            anchor.followup = record
            anchor.save(update_fields=["followup"])
            ops.audit(member, action)
            return redirect(request.path)
    except store.Conflict:
        return render(request, "changed.html", context, status=409)
    except finance.Hold as error:
        context["error"] = str(error)
    context.update(first=first, anchor=anchor, case=record, providers=providers, subsequent=subsequent,
                   questions=QUESTIONS, outcomes=OUTCOMES, result=finance.review(first.data, anchor.data),
                   token=_issue(request, member, "investigation", binding) if owner else "")
    if record:
        target = ids.get(record.get("target"))
        observations = []
        for revision in subsequent:
            limit = record["limit"]
            above = limit and money(revision.data["total"], aggregate=True) > money(limit, aggregate=True)
            observations.append((revision, movement(anchor, revision, record["provider"]), above))
        context.update(question=QUESTIONS[record["question"]], observations=observations,
                       status=OUTCOMES[record["outcome"]] if target else None, target=target,
                       closed=target and record.get("outcome") == "reviewed")
    return render(request, "investigate.html", context, status=422 if context.get("error") else 200)
