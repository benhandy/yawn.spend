"""Server-rendered pilot. Only a successful, explicitly confirmed save writes evidence."""

from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import finance, store
from .report import render_brief


def _owner(request):
    member = store.member(request.user, request.session)
    if member.role != "owner":
        raise PermissionDenied
    return member


def _salt(request, member, purpose):
    return f"pilot.{purpose}.{member.user_id}.{member.workspace_id}.{request.session.session_key}"


def _issue(request, member, purpose, data=None):
    # Signed, not secret. The browser holds the preview, never an original upload
    # or a reusable server-side handle. Restart, logout and writes invalidate it.
    return signing.dumps([member.workspace.generation, data],
                         salt=_salt(request, member, purpose), compress=True)


def _read(request, member, purpose):
    try:
        generation, data = signing.loads(request.POST.get("token", ""),
                                         salt=_salt(request, member, purpose), max_age=900)
    except signing.BadSignature:
        raise store.Conflict from None
    if purpose != "save" and generation != member.workspace.generation:
        raise store.Conflict
    return generation, data


def _context(member, history):
    business = member.workspace.name
    if store.BUSINESSES:
        business += f" · Workspace {member.workspace_id}"
    return dict(business=business, owner=member.role == "owner",
                history=history, sample_csv="/example.csv", sample_xlsx="/example.xlsx")


def _selection(member, history, pk):
    if pk is not None:
        return [store.get(member, pk)]
    return sorted(history, key=lambda revision: revision.start)


def _revision_ids(selected):
    return ",".join(str(revision.pk) for revision in selected)


def _workspace(request, member, pk=None, *, error="", status=200):
    history = store.history(member)
    selected = _selection(member, history, pk)
    periods = [r.data for r in selected]
    context = _context(member, history)
    context.update(periods=periods, result=finance.review(*periods) if periods else None,
                   error=error, brief_url=(f"/period/{pk}/brief/" if pk else
                                           f"/brief/?revisions={_revision_ids(selected)}"),
                   token=_issue(request, member, "preview") if context["owner"] else "")
    return render(request, "workspace.html", context, status=status)


@login_required
@require_GET
def workspace(request, pk=None):
    if store.BUSINESSES and pk is None and not request.session.get("workspace"):
        return redirect("/choose/")
    return _workspace(request, store.member(request.user, request.session), pk)


def _conflict(request):
    return _workspace(request, _owner(request), status=409, error=(
        "This review expired or the workspace changed. Nothing was changed by this request. "
        "Check the saved periods and start again."))


@login_required
@require_POST
def preview(request):
    member = _owner(request)
    try:
        _read(request, member, "preview")
        file = request.FILES.get("file")
        if not file:
            raise finance.Hold("Choose one billing export to preview.")
        data = finance.parse(file.read(), Path(file.name).suffix[1:].lower())
        # A deletion or another save during parsing invalidates this preview.
        member = _owner(request)
        _read(request, member, "preview")
        history = store.history(member)
        matching = next((r for r in history if (r.data["start"], r.data["end"]) ==
                         (data["start"], data["end"])), None)
        others = [r.data for r in history if r != matching]
        if len(others) > 1:
            raise finance.Hold("Two periods are saved. To correct one, match its dates exactly.")
        if matching and matching.data["currency"] != data["currency"]:
            raise finance.Hold("Use the same currency as the saved period.")
        if others:
            # Check comparability now. Show the change only after the scope attestation.
            finance.review(data, others[0])
        result = finance.review(data)
    except finance.Hold as error:
        return _workspace(request, member, error=str(error), status=422)
    except store.Conflict:
        return _conflict(request)
    context = _context(member, history)
    context.update(candidate=data, periods=[data], result=result, others=others,
                   replacing=matching, duplicate=bool(matching and matching.data == data),
                   token=_issue(request, member, "save", data))
    return render(request, "preview.html", context)


@login_required
@require_POST
def save(request):
    member = _owner(request)
    if request.POST.getlist("scope") != ["yes"]:
        return _workspace(request, member, status=422, error=(
            "Check who the export belongs to and confirm the billing scope before saving."))
    try:
        generation, data = _read(request, member, "save")
        # The transaction permits a lost-response retry only for identical current data.
        store.save(member, generation, data)
    except store.Conflict:
        return _conflict(request)
    messages.success(request, "Period saved.")
    return redirect("/")


@login_required
@require_http_methods(["GET", "POST"])
def delete(request):
    member = _owner(request)
    if request.method == "GET":
        context = _context(member, store.history(member))
        context["token"] = _issue(request, member, "delete")
        return render(request, "delete.html", context)
    if request.POST.get("confirm") != "yes":
        return _workspace(request, member, status=422, error="Deletion was not confirmed.")
    try:
        _read(request, member, "delete")
        store.erase(member, member.workspace.generation)
    except store.Conflict:
        return _conflict(request)
    messages.success(request, "Saved periods and evidence deleted.")
    return redirect("/")


@login_required
@require_GET
def brief(request, pk=None):
    member = store.member(request.user, request.session)
    selected = _selection(member, store.history(member), pk)
    if not selected:
        raise Http404
    # A correction creates a fresh ID. Compare the very same records that will
    # be exported, so a change between page load and download cannot go unnoticed.
    if ("revisions" in request.GET or (store.BUSINESSES and pk is None)) and (
        request.GET.get("revisions") != _revision_ids(selected)
    ):
        return HttpResponse("The saved periods changed. Reload the workspace before downloading.",
                            status=409, content_type="text/plain")
    result = finance.review(*(revision.data for revision in selected))
    return HttpResponse(render_brief(selected, result), content_type="text/plain; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="yawn-spend-review.txt"'})


@login_required
@require_GET
def example(request, extension):
    member = store.member(request.user, request.session)
    slug = {"Aster Studio": "aster", "Birch Works": "birch"}.get(member.workspace.name)
    if store.BUSINESSES:
        slug = slug or "aster"
    if not slug:
        raise Http404
    file = settings.ROOT / "examples" / "pilot" / f"{slug}.{extension}"
    return FileResponse(file.open("rb"), as_attachment=True, filename=file.name)
