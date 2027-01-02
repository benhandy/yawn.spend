"""Private intake. Browser forms hold signed references, never billing projections."""
from pathlib import Path
import secrets
from uuid import uuid4
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.http import Http404
from django.views.decorators.http import require_GET, require_POST
from pilot import finance, store
from pilot.views import _owner, _context, _issue, _read
from . import jobs, ops, periods, reviews


def cost_envelope(get_response):
    """One local streaming upload at a time. Shared and other routes keep their existing limits."""
    from threading import BoundedSemaphore
    from django.conf import settings
    from django.http import HttpResponse
    from .full_bill import MAX_FILE
    slot = BoundedSemaphore(1)

    def handle(request):
        if (request.path_info != "/budget/full/" or request.method != "POST" or
                request.content_type != "multipart/form-data" or getattr(settings, "SHARED_REHEARSAL", False)):
            return get_response(request)
        if not slot.acquire(blocking=False):
            return HttpResponse("Another file is processing. Try again shortly.", status=429, content_type="text/plain")
        try:
            request.local_envelope_limit = MAX_FILE + 64_000
            return get_response(request)
        finally:
            slot.release()
    return handle


def authorize_upload(get_response):
    def check(request):
        if request.path_info == "/budget/full/" and request.method == "POST" and request.content_type == "multipart/form-data":
            from django.core.files.uploadhandler import TemporaryFileUploadHandler
            _owner(request)
            request.upload_handlers = [TemporaryFileUploadHandler(request)]
        if request.method == "POST" and (request.path_info == "/preview/" or (request.path_info in ("/budget/", "/budget/native/", "/budget/invoice/", "/budget/providers/") and request.content_type == "multipart/form-data")):
            _owner(request)
        return get_response(request)
    return check


def changed(request, member):
    return render(request, "changed.html", _context(member, []), status=409)


@login_required
@require_POST
def preview(request):
    member = _owner(request)
    parent = None
    try:
        generation, request_id = _read(request, member, "preview")
        repair = None
        if isinstance(request_id, list):
            request_id, parent = request_id
            if request.POST.getlist("confirmed") != ["yes"]:
                raise finance.Hold("Confirm the source records before checking a replacement.")
            repair = parent, request.POST.getlist("decision")
        pair = None
        if "source_bytes" in request.POST:
            size = request.POST.get("source_bytes", "")
            if (parent or len(request.POST.getlist("source_bytes")) != 1
                    or not size.isascii() or not size.isdecimal() or len(size) > 7
                    or request.POST.getlist("confirmed") != ["yes"]
                    or len(request.POST.getlist("decision")) != 1):
                raise finance.Hold("Confirm the original posting references before previewing both exports.")
            pair = int(size), request.POST["decision"]
        file = request.FILES.get("file")
        if not file or len(request.FILES.getlist("file")) != 1:
            raise finance.Hold("Choose one billing export to preview.")
        job = jobs.enqueue(member, generation, file.read(), Path(file.name).suffix[1:].lower(),
                           request_id=request_id, repair=repair, pair=pair)
    except finance.Hold as error:
        ops.observe("preview_rejected")
        if parent:
            context = _context(member, [])
            context.update(error=str(error), parent=parent)
            return render(request, "retry.html", context, status=503 if str(error) == jobs.PAUSED else 422)
        return reviews.show(request, member, error=str(error),
                            status=503 if str(error) == jobs.PAUSED else 422)
    except store.Conflict:
        return changed(request, member)
    return redirect(f"/imports/{job.pk}/")


@login_required
@require_GET
def status(request, pk):
    member = _owner(request)
    context = _context(member, [])
    try:
        job = jobs.lookup(member, pk)
        context.update(job=job, pending=job.state in ("queued", "running"))
        if job.state in ("duplicate", "accepted"):
            try:
                store.get(member, job.revision_id)
            except Http404:
                context["superseded"] = True
        if ops.paused() and job.state in jobs.ACTIVE:
            return reviews.show(request, member, error=jobs.PAUSED, status=503)
        if job.state in ("held", "failed") and job.source_job:
            context["retry"] = (job.generation == member.workspace.generation
                                and jobs.retry_case(member, job))
        if job.state == "held":
            # Advisory copy only. The parser and repair path remain authoritative.
            if not job.source_job and job.message.startswith(("Missing charges for ", "Total row ")):
                context.update(source_request=True, missing_day=job.message.startswith("Missing charges for "))
                if job.generation == member.workspace.generation and not ops.paused():
                    context["retry_token"] = _issue(request, member, "preview", str(uuid4()))
            case = jobs.repeat_case(job, member.workspace.generation)
            if case:
                context.update(case=case, expires=job.created + jobs.TTL, paused=ops.paused(),
                               token=_issue(request, member, "preview", [str(uuid4()), str(pk)]))
                return render(request, "repeat.html", context)
        if job.state == "ready":
            data = jobs.result(member, pk)
            history = store.history(member)
            matching = periods.validate(data, history)
            others = [row.data for row in history if row != matching]
            context.update(candidate=data, periods=[data], result=finance.review(data),
                           others=others[:1], replacing=matching, recurring=True,
                           duplicate=bool(matching and matching.data == data),
                           token=_issue(request, member, "save", str(pk)))
            ops.audit(member, "preview.read")
            return render(request, "preview.html", context)
    except store.Conflict:
        return changed(request, member)
    except finance.Hold as error:
        return reviews.show(request, member, error=str(error),
                            status=503 if str(error) == jobs.PAUSED else 422)
    if context["pending"]:
        context["nonce"] = secrets.token_urlsafe(24)
    response = render(request, "progress.html", context)
    if context["pending"]:
        response.progress_nonce = context["nonce"]
        response["X-Import-State"] = "pending"
    return response


@login_required
@require_POST
def cancel(request, pk):
    member = _owner(request)
    try:
        jobs.cancel(member, pk)
    except store.Conflict:
        return changed(request, member)
    messages.success(request, "Import canceled. Saved periods are unchanged.")
    return redirect("/")


@login_required
@require_POST
def save(request):
    member = _owner(request)
    if request.POST.getlist("scope") != ["yes"]:
        return reviews.show(request, member, error="Confirm ownership and billing scope before saving.",
                            status=422)
    try:
        _, pk = _read(request, member, "save")
        revision = jobs.accept(member, pk)
    except store.Conflict:
        return changed(request, member)
    except finance.Hold as error:
        return reviews.show(request, member, error=str(error),
                            status=503 if str(error) == jobs.PAUSED else 422)
    messages.success(request, f"Saved {revision.start} to {revision.end} · Revision {revision.version}.")
    return redirect("/")
