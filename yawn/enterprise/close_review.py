"""One current statement and one current closed monitor in a locked workspace."""
import secrets
from urllib.parse import urlencode

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from evidence.ingest import money, display
from pilot import store
from pilot.views import _context, _issue, _read
from . import close_math, decision_close, governance, ingest, issued, monitor, native_cost, ops, watch
from .models import BudgetEvent, Revision, Workspace


def eligibility(state, coverage, warning, revision):
    policy = state["policy"]
    if not policy or policy.get("synthetic") or policy.get("kind") != "USD":
        return "Use an imported USD service period. Simulated feeds and credit pools stay separate."
    if warning or coverage["status"] != "closed" or state["result"]["status"] != "closed":
        return "Resolve any pending evidence and finish all UTC days before comparing a bill."
    if not revision:
        return "Save a statement in Spending for these exact dates. Include a printed Total."
    if not revision.data["checked"] or revision.data["currency"] != "USD":
        return "A reported total alone is insufficient. Supply a USD bill with a matching printed Total."
    if policy["scope"].count(" / ") != 1:
        return "This monitor needs a source-backed Account / Scope. Do not guess or rename the account."
    return ""


def daily_changes(pair, report):
    changes = close_math.differences(pair)
    usage = {row["date"]: row for row in pair["usage"]["rows"]}
    billed = {}
    for row in pair["statement"]["rows"]:
        billed.setdefault(row["date"], []).append(row)
    for change in changes:
        day = change["date"]
        lines = billed[day]
        change.update(cost=usage[day]["amount"], meter=usage[day], charges=lines,
                      charge=display(sum(money(line["amount"]) for line in lines)))
        if report:
            change["native_lines"] = [line for line in report["lines"] if line["start"][:10] == day]
            change["usage"] = ", ".join(str(line["number"]) for line in change["native_lines"])
    return changes


def movement(changes):
    """Sum daily magnitudes at source precision after netting all lines within a UTC day."""
    total = sum(money(row["difference"].lstrip("+-"), aggregate=True) for row in changes)
    return readable(display(total))


def brief(record, revision, forecasts, report=None, decision=None):
    pair = record["pair"]
    usage = pair["usage"]
    changes = daily_changes(pair, report)
    next_step = ("Check unmatched charges and rates." if pair["outcome"] == "variance" else
                 "Same total, different days. Request the daily allocation from the issuer."
                 if changes else "Arithmetic agreement only. Verify source documents independently.")
    lines = ["yawn.spend / Service close · Fictional data", record["rule"], record["saved"],
             f"{usage['account']} / {usage['scope']} · {usage['start']} to {usage['end']} UTC",
             f"Usage revision {record['usage']} · Spending {revision.pk} v{revision.version}",
             "", "01   Service charges",
             f"Recorded USD {usage['total']} · Statement USD {pair['statement']['total']}",
             f"Statement minus usage · USD {signed(pair)}",
             f"Days with differences · {len(changes)}",
             f"Absolute movement · USD {movement(changes)} · sum of unsigned daily gaps, never an amount due.",
             next_step,
             "Service charges only. Excludes tax, credits, prior balances and payments.",
             "No proof of authenticity, settlement, cause or savings.", ""]
    lines.extend([*decision_close.brief(decision), ""])
    lines.append("02   Daily exceptions" if changes else "02   No daily exceptions")
    if changes and not report:
        lines.append("Usage combines all providers. These rows cannot tell us which provider accounts for the difference.")
    for change in changes:
        lines.append("Recorded USD {cost} · billed USD {charge}".format(**change))
        lines.append("{date} · USD {difference} · usage row {usage} · statement rows {statement}".format(**change))
    lines.extend(["", "03   Forecast history"])
    for label, details in forecasts.get("blocks", []):
        lines.extend([label, *details])
    if not forecasts:
        lines.append("No eligible forecast issued before close.")
    lines.extend(["", "04   Supporting evidence"])
    if report:
        lines.extend(["", report["profile"], report["rule"], "Cost file SHA-256 " + report["digest"],
                      "Usage row references above point to the original CSV. End times exclusive."])
        for row in report["lines"]:
            lines.append("Row {number} · {ref} · {start} to {end} · USD {amount}".format(**row))
        lines.append("Derived daily usage below uses internal row numbers.")
    if revision.data.get("statement_hash"):
        lines.append("Statement file SHA-256 " + revision.data["statement_hash"])
    for kind in ("usage", "statement"):
        part = pair[kind]
        lines.extend(["", f"{kind} · {part['document']} · through {part['end']} UTC",
                      "Evidence text SHA-256 " + part["digest"]])
        for row in part["rows"]:
            lines.append(f"Row {row['number']} · {row['line']} · {row['date']} · "
                         f"{row['provider']} · USD {row['amount']}")
    lines.append(f"Spending Total row {revision.data['control']}. Statement rows follow the saved order.")
    return "\n".join(lines) + "\n"


def readable(text):
    whole, dot, decimals = text.partition(".")
    return ("+" if whole.startswith("+") else "-" if whole.startswith("-") else "") + (
        f"{abs(int(whole)):,}" + dot + decimals)


def signed(pair):
    value = pair["difference"]
    return value if value.startswith("-") or value == "0" else "+" + value


def matching_pair(report, meter, detail, state, revision):
    pair = close_math.compare(meter, detail)
    if report and any(row["provider"] != report["provider"] for row in pair["statement"]["rows"]):
        raise ValueError("Check the provider on every statement row against the cost export.")
    return close_math.bind(pair, state, revision.data)


def _assessment(workspace, state, coverage, warning, revision):
    """Shared binding and freshness checks under the selected workspace lock."""
    hold = eligibility(state, coverage, warning, revision)
    usage = BudgetEvent.objects.filter(workspace=workspace, action="import").order_by("-pk").first()
    if not hold and (not usage or usage.snapshot["rows"] != state["rows"]):
        hold = "The original accepted daily import is unavailable."
    report = usage.snapshot.get("cost_report") if not hold else None
    detail = revision.data.get("service") if not hold else None
    if not hold and state.get("native") and not report:
        hold = "The original cost export is unavailable."
    if report and (report["digest"] != state.get("native") or report["rule"] != "cost-v1"
                   or report["rows"] != state["rows"]):
        hold = "Review the original cost report before comparing."
    binding = revision.close_check if revision else None
    current = bool(not hold and binding and binding["usage"] == usage.pk
                   and binding["rule"] == close_math.RULE and binding["statement"] == revision.pk)
    ready = None
    mismatch = ""
    if report and detail and not hold:
        try:
            ready = matching_pair(report, native_cost.evidence(report), detail, state, revision)
            if current and ready != binding["pair"]:
                hold = "The original evidence changed. Recheck the saved documents."
                current = False
        except ValueError as exc:
            mismatch = str(exc)
            current = False
    return hold, usage, report, detail, current, ready, mismatch


def evidence_id(binding):
    """A locator, never an access grant. A rebind changes the saved timestamp."""
    return f"{binding['statement']}.{binding['usage']}.{binding['saved']}"


def overview(seat, state, source, now, *, with_rows=False):
    """Only a live, revision-bound comparison can identify a specific amount."""
    policy = state["policy"]
    if not policy or state.get("result", {}).get("status") != "closed":
        return {}
    workspace = store._workspace(seat)
    revision = Revision.objects.filter(workspace=workspace, start=policy["start"], end=policy["end"]).first()
    if not revision or not revision.close_check:
        return {}
    coverage, warning, _ = monitor.signals(state, source, now, seat.role == "owner")
    _, _, report, _, current, _, _ = _assessment(workspace, state, coverage, warning, revision)
    if not current:
        return {"settlement": {"label": "Recheck the bill"}}
    pair = revision.close_check["pair"]
    changes = close_math.differences(pair)
    if not changes:
        return {}
    label = (f"USD {readable(signed(pair))} unexplained" if pair["difference"] != "0"
             else "Same total, different days")
    url = "/budget/close/?" + urlencode({"evidence": evidence_id(revision.close_check)})
    summary = dict(label=label, url=url,
                billed=readable(pair["statement"]["total"]),
                recorded=readable(pair["usage"]["total"]), count=len(changes),
                day=changes[0]["date"] if len(changes) == 1 else "")
    if len(changes) > 1:
        summary.update(absolute=movement(changes), offset=pair["difference"] == "0")
    context = {"settlement": summary}
    if with_rows and len(changes) == 1:
        # A small single-day exception can travel with the checked totals.
        # Leave large item lists on the revision-bound close page.
        row = daily_changes(pair, report)[0]
        if len(row["charges"]) + len(row.get("native_lines", [])) <= 12:
            context["dispute"] = dict(row=row, pair=pair, native=bool(report))
    return context


def exception(seat, state, source, now):
    return overview(seat, state, source, now).get("settlement", {}).get("label", "")


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def review(request):
    seat = store.member(request.user, request.session)
    Workspace.objects.select_for_update().get(pk=seat.workspace_id)
    seat = store.member(request.user, request.session)
    workspace = seat.workspace = store._workspace(seat)
    now = timezone.now()
    state = watch.read(seat, include_issued=True)
    source = ingest.read(seat, now=now)
    owner = seat.role == "owner"
    coverage, warning, _ = monitor.signals(state, source, now, owner)
    policy = state["policy"]
    revision = Revision.objects.filter(workspace=workspace, start=policy["start"],
                                       end=policy["end"]).first() if policy else None
    hold, usage, report, detail, current, ready, mismatch = _assessment(workspace, state, coverage, warning, revision)
    binding = revision.close_check if revision else None
    if "evidence" in request.GET and (
        not current or request.GET.getlist("evidence") != [evidence_id(binding)]
    ):
        return render(request, "changed.html", {**_context(seat, []), "expired_close": True}, status=409)
    version = [seat.pk, state["version"], source["version"], revision.pk if revision else None,
               close_math.RULE, binding["saved"] if binding else None]
    forecasts = issued.describe(state.get("issued")) if not hold else {}
    decision = decision_close.review(BudgetEvent.objects.filter(workspace=workspace), state, report,
                                     statement=binding["pair"]) if current else None
    error = ""
    if request.method == "POST":
        try:
            action = request.POST.get("action")
            if action != "export" and not owner:
                raise PermissionDenied
            if action == "export" and not governance.may_export(seat):
                raise PermissionDenied
            if (any(len(v) != 1 for _, v in request.POST.lists())
                    or _read(request, seat, "close")[1] != version or hold):
                raise store.Conflict
            if action == "export":
                if not current:
                    raise store.Conflict
                ops.audit(seat, "close.export")
                name = f'service-close-{binding["statement"]}-v{revision.version}-usage-{binding["usage"]}.txt'
                return HttpResponse(brief(binding, revision, forecasts, report, decision),
                                    content_type="text/plain; charset=utf-8",
                                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
            if action != "bind" or request.POST.get("confirm") != "yes" or ops.paused():
                raise ValueError("Confirm independent documents and check that imports are enabled.")
            if (report and "usage" in request.POST) or (detail and "statement" in request.POST):
                raise store.Conflict
            meter = native_cost.evidence(report) if report else request.POST.get("usage", "")
            pair = ready or matching_pair(report, meter, detail or request.POST.get("statement", ""), state, revision)
            if binding:
                if binding["usage"] == usage.pk:
                    meter = binding["pair"]["usage"]
                    if any(meter[k] != pair["usage"][k] for k in meter if k != "digest"):
                        raise ValueError("This usage revision already has different source evidence.")
                original = binding["pair"]["statement"]
                if any(original[k] != pair["statement"][k] for k in original if k != "digest"):
                    raise ValueError("This bill already has different source evidence. Check its original account, "
                                     "scope, document and lines or accept a corrected statement in Spending.")
            if request.POST.get("bill") != str(revision.pk):
                raise store.Conflict
            revision.close_check = dict(usage=usage.pk, statement=revision.pk, rule=close_math.RULE,
                                        saved=now.isoformat(), pair=pair)
            revision.save(update_fields=["close_check"])
            workspace.generation += 1
            workspace.save(update_fields=["generation"])
            ops.audit(seat, "close." + pair["outcome"])
            return redirect("/budget/close/")
        except store.Conflict:
            return render(request, "changed.html", _context(seat, []), status=409)
        except ValueError as exc:
            error = str(exc) + " The previous accepted evidence is unchanged."
    context = _context(seat, [])
    if ready and not current and owner:
        pending = close_math.differences(ready)
        context.update(preview_delta=readable(signed(ready)), count=len(pending),
                       preview_absolute=movement(pending))
    context.update(mismatch=mismatch, policy=policy, bill=revision, hold=hold, error=error, forecasts=forecasts,
                   token=_issue(request, seat, "close", version), header=close_math.HEADER,
                   can_export=governance.may_export(seat), nonce=secrets.token_urlsafe(24),
                   reopened=bool(binding and not current), report=report, detail=detail,
                   sources=[k for k, available in (("usage", report), ("statement", detail)) if not available])
    if current:
        pair = binding["pair"]
        changes = daily_changes(pair, report)
        context.update(record=binding, pair=pair, decision_close=decision, delta=readable(signed(pair)),
                       absolute=movement(changes),
                       recorded=readable(pair["usage"]["total"]), billed=readable(pair["statement"]["total"]),
                       changes=changes, parts=[pair["usage"], pair["statement"]])
    response = render(request, "service_close.html", context, status=422 if error else 200)
    response.progress_nonce = context["nonce"]
    return response
