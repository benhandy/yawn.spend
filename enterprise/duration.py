"""No change to series eligibility. Inspect two full windows temporarily."""
import json
from decimal import Decimal, localcontext

from cryptography.fernet import InvalidToken
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from evidence.ingest import display, money
from pilot import finance, store
from pilot.views import _context, _owner
from . import jobs, ops, periods


def measure(data):
    days = len({r["date"] for r in data["rows"]})
    amount = money(data["total"], aggregate=True)
    with localcontext() as ctx:
        ctx.prec = 46
        rate = Decimal(data["total"]) / days
        rounded = rate.quantize(Decimal("0.000001"))
        label = ("≈ " if rounded != rate else "") + finance._amount(format(rounded, "f"))
    return dict(data=data, days=days, amount=amount, rate=label)


def compare(earlier, later):
    # Direction comes from integer cross products, never rounded display strings.
    difference = later["amount"] * earlier["days"] - earlier["amount"] * later["days"]
    return dict(change=finance._signed(display(later["amount"] - earlier["amount"])),
                direction="higher" if difference > 0 else "lower" if difference < 0 else "unchanged")


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def worksheet(request, pk):
    member = _owner(request)
    context = _context(member, [])
    try:
        job = jobs.lookup(member, pk)
        if job.state != "held" or job.source_choice != "duration" or job.generation != member.workspace.generation:
            raise store.Conflict
        data = json.loads(jobs._open(job, "duration"))
        history = store.history(member)
        if not periods.inspectable(data, history):
            raise store.Conflict
    except (store.Conflict, InvalidToken, OSError):
        return render(request, "changed.html", context, status=409)
    saved = history[0]
    pair = sorted([saved.data, data], key=lambda p: p["start"])
    measures = [measure(p) for p in pair]
    context.update(periods=pair, measures=measures, saved=saved)
    status = 200
    if request.method == "POST":
        if request.POST.getlist("scope") != ["yes"]:
            context["error"] = "Check account coverage, units, filters and date boundaries first."
            status = 422
        else:
            context["result"] = compare(*measures)
            ops.audit(member, "duration.read")
    return render(request, "duration.html", context, status=status)
