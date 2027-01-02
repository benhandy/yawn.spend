"""Stateless check against a selected pair. No saved answers or sign-off."""
import re
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from pilot import finance, store
from pilot.views import _context
from . import governance, ops, periods


def mismatch(fields, leaders, data):
    provider = fields.get("provider")
    if provider not in leaders:
        return "Check which provider moved most in the direction of the total change. Choose a provider present in both exports."
    amount = fields.get("amount", "").strip()
    if not re.fullmatch(r"[+-]?[0-9]{1,24}(?:\.[0-9]{1,12})?", amount) or (
            Decimal(amount) != Decimal(leaders[provider])):
        return "Subtract the earlier provider total from the later one. Keep every decimal and use a minus for a decrease."
    for key, period in zip(("earlier", "later"), data):
        if not any(row["provider"] == provider and str(row["number"]) == fields.get(key)
                   for row in period["rows"]):
            return f"Choose a charge row for that provider from the {key} export. Count the header as row 1."
    return ""


@login_required
@require_http_methods(["GET", "POST"])
def check(request, earlier, later):
    member = store.member(request.user, request.session)
    context = _context(member, [])
    try:
        pair = periods.resolve(store.history(member), [str(earlier), str(later)])
    except store.Conflict:
        return render(request, "changed.html", context, status=409)
    data = [row.data for row in pair]
    result = finance.review(*data)
    drivers = result["drivers"]
    leaders = {d["provider"]: d["change"] for d in drivers
               if d["change"] == drivers[0]["change"] and result["change"] != "0.00"
               and "Absent" not in (d["before"], d["after"])}
    error = ""
    if request.method == "POST":
        error = mismatch(request.POST, leaders, data) if leaders else "Review this pair manually."
    context.update(export_allowed=governance.may_export(member), pair=pair, periods=data, leaders=leaders,
                   names=sorted(d["provider"] for d in drivers),
                   answer=request.POST, error=error,
                   matched=result if request.method == "POST" and not error else None)
    ops.audit(member, "review.read")
    return render(request, "crosscheck.html", context, status=422 if error else 200)
