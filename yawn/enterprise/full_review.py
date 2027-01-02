"""Monthly cost exports live separately from the single-service budget."""
from datetime import date, timedelta
from hashlib import sha256
import json
import secrets

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Sum
from django.db.models.functions import Length, Cast
from django.db.models import TextField
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from evidence.ingest import check
from pilot import store
from pilot.views import _context, _issue, _read
from . import full_history as history, governance, ops, parser
from . import briefs, cases, month_brief, month_context, month_story
from .models import BudgetWatch, CostReview, Workspace

URL = "/budget/full/"
PURPOSE = "monthly-cost-v4"


def tickets(request, seat):
    _, (member, key, digest, invoice, stamp) = _read(request, seat, PURPOSE)
    if seat.pk != member or any(len(v) != 1 for _, v in request.POST.lists()):
        raise store.Conflict
    return key, digest, invoice, stamp


def parse(request, action):
    upload = request.FILES.get("source")
    check(upload and not ops.paused(), "Choose one file while imports are enabled.")
    if getattr(settings, "SHARED_REHEARSAL", False):
        from . import entitlements, shared
        check(shared.admit("preview", upload.size, entitlements.limit("MB_PER_MINUTE") * 1_000_000),
              "The preview service is busy. Try again in a minute.")
    if action == "invoice":
        if upload.name.lower().endswith(".pdf"):
            check(upload.size <= 1_000_000, "Use one text invoice PDF up to 1 MB.")
            return {"locator": parser.invoice(upload.read(), "pdf")}
        check(upload.size <= 200_000, "Use a single original invoice summary up to 200 KB.")
        return dict(parser.full_invoice(upload.read(), request.POST.get("provider", "Azure")),
                    filename=upload.name)
    return parser.full(upload, local=not getattr(settings, "SHARED_REHEARSAL", False))


@login_required
@require_http_methods(["GET", "POST"])
def review(request):
    seat = store.member(request.user, request.session)
    action = request.POST.get("action") if request.method == "POST" else ""
    error, data = "", None
    try:
        if request.method == "POST":
            if action != "export" and seat.role != "owner":
                raise PermissionDenied
            tickets(request, seat)
            if action in ("preview", "save", "invoice"):
                try:
                    data = parse(request, action)
                except ValueError as exc:
                    error = str(exc)
                except RuntimeError:
                    error = "Processing stopped. Try the original export again. Saved reviews are unchanged."
        with transaction.atomic():
            return locked(request, seat, action, data, error)
    except store.Conflict:
        return render(request, "changed.html", _context(seat, []), status=409)


def persist(seat, query, summary, pages, old, invoice, post):
    check(not ops.paused() and post.get("confirm") == "yes", "Check scope before saving.")
    if old:
        check(post.get("corrected") == "yes" or invoice and not old.invoice and post.get("action") == "match",
              "Confirm the correction before replacing a saved result.")
    usage = query.aggregate(count=Count("pk"), size=Sum(Length(Cast("pages", TextField()))))
    limit = 32_000_000 if getattr(settings, "SHARED_REHEARSAL", False) else 96_000_000
    # Include JSON array punctuation and separators in the same unit as the stored pages.
    cost = 2 + sum(len(page) + 2 for page in pages) + 2 * max(0, len(pages) - 1)
    check(usage["count"] < 60 and (usage["size"] or 0) + cost <= limit,
          "This workspace has reached its local review storage limit. Existing evidence is unchanged.")
    watch, _ = BudgetWatch.objects.get_or_create(workspace=seat.workspace)
    summary = dict(summary, reconciliation_version=1,
                   comparison=previous(query, summary).values_list("pk", flat=True).first())
    saved = CostReview.objects.create(watch=watch, provider=summary["provider"], month=summary["start"],
                                      summary=summary, pages=pages, invoice=invoice,
                                      revision=old.revision+1 if old else 1)
    cases.refresh(seat, saved)
    seat.workspace.generation += 1
    seat.workspace.save(update_fields=["generation"])
    ops.audit(seat, "cost.matched" if invoice else "cost.recorded")
    return redirect(f"{URL}?review={saved.pk}")


def previous(query, summary):
    first = date.fromisoformat(summary["start"])
    return query.filter(provider=summary["provider"], month=(first-timedelta(days=1)).replace(day=1)
                        ).defer("pages").order_by("-pk")


def verify_control(query, summary, doc):
    """An older control must not reappear as a correction after a reissue."""
    history.compare_invoice(summary, doc)
    previous_docs = query.filter(provider=summary["provider"], month=summary["start"],
                                 invoice__isnull=False).order_by("-pk").values_list("invoice", flat=True)
    def terms(item):
        return tuple(item[k] for k in ("ref", "payer", "issuer", "before", "tax", "total"))
    previous_terms = [terms(item) for item in previous_docs]
    check(not previous_terms or terms(doc) == previous_terms[0] or terms(doc) not in previous_terms,
          "These invoice totals belong to a superseded check. Confirm the latest reissue first.")


def proof_page(request, query, ctx, old, prior, story):
    params = request.GET
    item = next((f for f in story["items_list"] if f["key"] == params["ref"]), None)
    if not item:
        raise store.Conflict
    row = prior if item.get("previous") and params.get("side") == "prior" else old
    try:
        page = int(params["block"]) if "block" in params else None
        evidence = month_story.evidence(row.summary, item, lambda i:
            query.filter(pk=row.pk).values_list(f"pages__{i}", flat=True).get(), page)
    except ValueError:
        raise store.Conflict from None
    proof = row.invoice if item["key"] == "invoice" else None
    ctx.update(evidence=evidence, finding=item, row=row, report=row.summary, invoice=proof,
               reconciliation=history.reconciliation(row.summary, proof),
               side="prior" if row == prior else "current")
    return render(request, "month_proof.html", ctx)


def locked(request, seat, action, data, error):
    Workspace.objects.select_for_update().get(pk=seat.workspace_id)
    seat = store.member(request.user, request.session)
    seat.workspace = store._workspace(seat)
    ctx = _context(seat, [])
    ctx["local_pair"] = not getattr(settings, "SHARED_REHEARSAL", False)
    export = governance.may_export(seat)
    query = CostReview.objects.filter(watch_id=seat.workspace_id)
    menu = list(query.only("pk", "month", "provider", "revision").order_by("-month", "-pk"))
    current = {}
    for item in menu:
        current.setdefault((item.provider, item.month), item.pk)
    key = request.GET.get("review", str(menu[0].pk) if menu else "")
    stamp = digest = invoice = None
    if request.method == "POST":
        if action != "export" and not ctx["owner"] or action == "export" and not export:
            raise PermissionDenied
        key, digest, invoice, stamp = tickets(request, seat)
    selected = next((r for r in menu if str(r.pk) == key), None)
    if key and not selected:
        raise store.Conflict
    latest = selected and current[(selected.provider, selected.month)] == selected.pk
    old = query.defer("pages").get(pk=selected.pk) if selected else None
    summary = old.summary if old else None
    proof = old.invoice if old else None
    preview = None
    try:
        if error:
            raise ValueError(error)
        if action in ("preview", "save"):
            check(data["end"] < str(timezone.now().date()), "Wait for this billing month to close.")
            check(not data["ref"] or not query.filter(provider=data["provider"], summary__ref=data["ref"]).exclude(
                month=data["start"]).exists(), "Invoice ID already belongs to another month.")
            prior = query.filter(provider=data["provider"], month=data["start"]).defer("pages").order_by("-pk").first()
            if prior:
                history.replacement(prior.summary, data)
                series = query.filter(provider=data["provider"], month=data["start"])
                repeated = series.filter(summary__fingerprint=data["fingerprint"])
                if history.restores_intervals(prior.summary, data):
                    repeated = repeated.exclude(summary__interval_gaps__gt=0)
                check(not repeated.exists(),
                      "These charges belong to a superseded review. Check the newest delivery.")
                if data.get("manifest"):
                    check(not series.filter(summary__manifest__run=data["manifest"]["run"]).exists(),
                          "This delivery ID belongs to a historical review. Check the newest delivery.")
            paired = data.pop("control", None)
            if paired:
                verify_control(query, data, paired)
            binding = sha256(json.dumps([data["digest"], data["sources"], data["version"], paired],
                                        sort_keys=True).encode()).hexdigest()
            if action == "save":
                if digest != binding or invoice:
                    raise store.Conflict
                pages = data.pop("pages")
                return persist(seat, query, data, pages, prior, paired, request.POST)
            preview = binding
            summary, proof = data, paired
            ctx.update(preview=True, replacing=prior)
        elif action in ("invoice", "match"):
            if not latest or digest:
                raise store.Conflict
            doc = data if action == "invoice" else invoice
            if not doc:
                raise store.Conflict
            if "locator" in doc:
                ctx["pdf"] = doc["locator"]
                raise ValueError("PDF references only. Verify the original pages. No comparison was saved.")
            verify_control(query, summary, doc)
            check(not proof or proof["digest"] != doc["digest"], "This invoice check is already saved.")
            if action == "match":
                return persist(seat, query, summary, old.pages, old, doc, request.POST)
            invoice = proof = doc
            ctx.update(matching=True, replacing=old if old.invoice else None)
        elif action in ("issue", "export"):
            if not latest or digest or invoice:
                raise store.Conflict
        elif request.method == "POST":
            raise store.Conflict
    except ValueError as exc:
        error = str(exc)
    if error and action == "preview":
        # Never put an older month's totals under a new selection's hold.
        ctx["recovering"] = True
        summary = None
    if summary:
        candidates = previous(query, summary)
        prior = candidates.first()
        saved_id = summary.get("comparison")
        current_id = prior.pk if prior else None
        if not preview and not ctx.get("matching") and not error:
            # Default to the latest comparison. Keep the original basis reachable
            # even after a correction, never silently rebind an open reference.
            basis = request.GET.get("basis", str(current_id or 0) if latest else str(saved_id or 0))
            if basis != str(current_id or 0) or not latest:
                if action:
                    raise store.Conflict
                if basis == str(saved_id or 0):
                    prior = candidates.filter(pk=saved_id).first()
                else:
                    prior = cases.recorded_basis(seat, old, basis)
                ctx.update(historical=True)
            story = month_story.findings(summary, proof, prior)
            month_brief.illustrate(story, summary, prior)
            movement = story["movement"]
            ctx.update(story=story, prior=prior, selected=old, basis=basis,
                       current_review=current[(old.provider, old.month)],
                       changed="comparison" in summary and saved_id != current_id, original=saved_id or 0,
                       review_url=f"?review={old.pk}&basis={basis}")
            if "ref" in request.GET and not action:
                return proof_page(request, query, ctx, old, prior, story)
            if latest and not ctx.get("historical"):
                ctx.update(month_context.outlook(seat, ctx["owner"]))
                if not request.GET and request.method == "GET" and selected:
                    ctx["revisit"] = month_brief.revisit(request.session, seat, menu, selected, basis)
                inputs, document, current_stamp = briefs.build(seat, old, prior, ctx, query)
                if action in ("issue", "export"):
                    if not stamp or stamp != current_stamp:
                        raise store.Conflict
                    return briefs.submit(seat, ctx, action, inputs, document, stamp)
                month_brief.changed_issue(seat, ctx, inputs, query)
                stamp = current_stamp
            else:
                ctx["editions"] = briefs.series(seat, old).only("number", "issued", "review", "basis", "watch_id", "provider", "month")
        else:
            movement = history.trend(summary, prior) if latest or preview else None
        for group in summary["groups"]:
            group["origin"] = history.coordinate(summary, group["first"])
        accounts = {g["account"] for g in summary["groups"]}
        services = {g["service"] for g in summary["groups"]}
        ctx.update(pairing_limit=history.pairing_limit(summary) if ctx["local_pair"] and summary["provider"] == "Azure" else "",
                   observed_ai=bool(month_story.select(summary, "ai")),
                   account_count=len(accounts), service_count=len(services), report=summary, invoice=proof, movement=movement,
                   reconciliation=history.reconciliation(summary, proof),
                   difference=history.compare_invoice(summary, proof) if proof else None)
        if not preview and request.GET.get("rows", "").isdigit():
            number = request.GET["rows"]
            if len(number) <= 7 and number.isascii() and 2 <= int(number) <= summary["count"]+1:
                index = (int(number)-2)//250
                page = query.filter(pk=old.pk).values_list(f"pages__{index}", flat=True).get()
                lines = history.page_rows(page)
                for line in lines:
                    line.insert(6, history.coordinate(summary, line[0]))
                    line[1] = summary["groups"][line[1]]
                ctx.update(lines=lines, requested=int(number), back=index*250+1 if index else None,
                           more=index*250+252 if index*250+250 < summary["count"] else None)
    if getattr(settings, "DEMO_MODE", False) and ctx["owner"]:
        from . import demo
        ctx["cedar"] = demo.cedar(seat)
    ctx.update(nonce=secrets.token_urlsafe(24), token=_issue(request, seat, PURPOSE,
               [seat.pk, key, preview, invoice if ctx.get("matching") else None, stamp]),
               error=error, menu=menu, selected=old, latest=latest, can_export=export)
    response = render(request, "full.html", ctx, status=422 if error else 200)
    response.progress_nonce = ctx["nonce"]
    return response
