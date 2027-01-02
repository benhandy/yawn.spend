"""A live trailing-year view of the twelve authoritative monthly decisions.

No annual approval and no stored copy. A missing month, scope change, or
returned decision prevents publication of the aggregate. Never sum editions.
"""
from datetime import timedelta
from hashlib import sha256
import json

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from evidence.ingest import display, money
from pilot import store
from pilot.views import _issue, _read
from . import briefs, close_desk, full_history, ops
from .models import BriefIssue, CloseEvent

PURPOSE = "year-record-v1"


def units(text):
    return money(text, aggregate=True)


def issuer_matches(row, prior):
    issuer = (row.invoice or {}).get("issuer")
    if not issuer or (row.provider == "AWS" and row.summary.get("seller") != issuer):
        return False
    return not prior or issuer == (prior.invoice or {}).get("issuer")


def assemble(rows, anchor, issued):
    index = {r.month: r for r in rows if r.provider == anchor.provider}
    cursor = anchor.month
    dates = [cursor]
    for _ in range(11):
        cursor = (cursor - timedelta(days=1)).replace(day=1)
        dates.insert(0, cursor)
    lines, records, differences = [], [], []
    prior = None
    for month in dates:
        row = index.get(month)
        line = dict(month=month, row=row, hold="", ai=None, delta=None)
        lines.append(line)
        if row is None:
            line["hold"] = "Missing month"
            prior = None
            continue
        source = briefs.snapshot(row)
        if row.summary["comparable"]:
            line["ai"] = source["ai"]
        if not row.closed:
            line["hold"] = row.state
        elif not row.summary["comparable"] or source["gap"] != "0" or source["ai"] is None:
            line["hold"] = "Check coverage"
        elif not issuer_matches(row, prior):
            line["hold"] = "Check invoice issuer"
        elif prior and "change" not in (full_history.trend(row.summary, prior) or {}):
            line["hold"] = "Scope changed"
        elif (issued.get(row.last.issue) != row.last.detail["document_sha256"] or
              row.last.detail["source"] != source or row.last.detail["target"] != row.target or
              row.last.detail["identifier"] != row.issue.identifier):
            line["hold"] = "Check decision"
        prior = row
        if line["hold"]:
            continue
        if row.target is not None:
            delta = units(source["ai"]) - units(row.target)
            differences.append((delta, month))
            line.update(delta=display(abs(delta)), direction="above" if delta > 0 else "below" if delta < 0 else "even")
        records.append(dict(month=month.isoformat()[:7], review=row.pk, revision=row.revision,
                            source_sha256=source["digest"], invoice_sha256=source["invoice"],
                            decision=row.last.pk, issue=row.issue.identifier,
                            issued_sha256=issued[row.last.issue], target=row.target,
                            **{k: source[k] for k in ("ai", "total", "tax", "payable")}))
    holds = [line for line in lines if line["hold"]]
    # Prefer an actionable source correction over its dependent comparison.
    present = [x for x in holds if x["row"]]
    action = next((x for x in present if x["row"].reason == "Source revised"), None)
    ctx = dict(lines=lines, holds=holds, action=action or next(iter(present or holds), None),
               confirmed=len(records), start=dates[0], end=dates[-1], anchor=anchor,
               absent=sum(x["row"] is None for x in holds), targets=len(differences),
               changed=sum(r["revision"] > 1 for r in records))
    scale = max((abs(v) for v, _ in differences), default=0)
    if scale:
        for line in lines:
            if line["delta"] is not None:
                length = units(line["delta"]) * 1000 // scale
                line.update(width=length, offset=1000-length if line["direction"] == "below" else 1000)
    if holds:
        return ctx
    amounts = {k: display(sum(units(r[k]) for r in records)) for k in ("ai", "total", "tax", "payable")}
    if len(differences) == 12:
        excess = sum(max(n, 0) for n, _ in differences)
        below = sum(max(-n, 0) for n, _ in differences)
        peak, when = max(differences)
        amounts.update(target=display(sum(units(r["target"]) for r in records)),
                       variance=display(excess-below), excess=display(excess), below=display(below),
                       over_months=sum(n > 0 for n, _ in differences))
        ctx.update(magnitude=display(abs(excess-below)),
                   direction="above" if excess > below else "below" if below > excess else "even")
        if peak > 0:
            ctx.update(peak=display(peak), peak_row=index[when])
    ctx.update(amounts=amounts, records=records)
    return ctx


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def year(request, pk):
    seat = briefs.access(request)
    if request.method == "POST" and seat.role != "owner":
        raise PermissionDenied
    ctx = close_desk.board(seat)
    rows = ctx["months"]
    anchor = next((r for r in rows if r.pk == pk), None)
    if not anchor:
        raise Http404
    choices = sorted((r for r in rows if r.provider == anchor.provider), key=lambda r: r.month, reverse=True)
    candidates = [r for r in choices if r.month <= anchor.month][:12]
    ids = [r.last.issue for r in candidates if r.closed]
    issued = {i.pk: briefs.checksum(i.document) for i in BriefIssue.objects.filter(
        watch_id=seat.workspace_id, pk__in=ids).only("document")}
    # Batch the current decisions instead of fetching one deferred detail per month.
    latest = {d.pk: d for d in CloseEvent.objects.filter(watch_id=seat.workspace_id,
              pk__in=[r.last.pk for r in candidates if r.closed])}
    for r in candidates:
        if r.closed:
            r.last = latest[r.last.pk]
    ctx.update(assemble(rows, anchor, issued), choices=choices)
    if not ctx["holds"]:
        previous = CloseEvent.objects.filter(watch_id=seat.workspace_id, provider=anchor.provider,
                    kind="closed", month__range=(ctx["start"], anchor.month)).order_by("month", "pk").distinct("month")
        first = {e.month: e for e in previous}
        revisions = []
        for line in ctx["lines"]:
            row = line["row"]
            initial = first[line["month"]]
            if initial.pk != row.last.pk:
                revisions.append(dict(row=row, original=initial.pk))
        if revisions:
            adjustments = []
            for field, label in [("ai", "Direct AI"), ("total", "Pretax charges"), ("tax", "Tax"),
                                 ("target", "Owner targets")]:
                if field == "target":
                    values = [e.detail["target"] for e in first.values()]
                    if None in values or "target" not in ctx["amounts"]:
                        old_count = sum(x is not None for x in values)
                        ctx["coverage_note"] = f"Owner targets recorded for {old_count} months originally and {ctx['targets']} now."
                        continue
                else:
                    values = [e.detail["source"][field] for e in first.values()]
                if None in values:
                    continue
                delta = units(ctx["amounts"][field])-sum(map(units, values))
                adjustments.append(dict(label=label, amount=display(abs(delta)),
                                        sign="up" if delta > 0 else "down" if delta < 0 else "unchanged"))
            ctx.update(adjustments=adjustments, revisions=revisions)
    if not ctx["holds"] and seat.role == "owner":
        body = dict(schema="yawn.year.v1", workspace=seat.workspace_id, provider=anchor.provider,
                    currency="USD", totals=ctx["amounts"], months=ctx["records"],
                    scope="Snapshot of twelve monthly decisions. Verify current status before reliance. "
                          "Direct AI excludes infrastructure and unclassified charges. Targets are owner inputs.")
        binding = [seat.pk, sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()]
        if request.method == "POST":
            try:
                if (request.POST.getlist("confirm") != ["yes"] or len(request.POST.getlist("token")) != 1
                        or ops.paused() or _read(request, seat, PURPOSE)[1] != binding):
                    raise store.Conflict
            except store.Conflict:
                pass
            else:
                ops.audit(seat, "year.exported")
                result = JsonResponse(dict(body, as_of=timezone.now().isoformat()))
                result["Content-Disposition"] = f'attachment; filename="year-{seat.workspace_id}-{pk}.json"'
                return result
        ctx["token"] = _issue(request, seat, PURPOSE, binding)
    if request.method == "POST":
        ctx["error"] = "The year changed or confirmation expired. Check the current monthly decisions."
        return render(request, "year.html", ctx, status=409)
    return render(request, "year.html", ctx)
