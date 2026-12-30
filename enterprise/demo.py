"""Local fictional identities and practice exports for the dedicated demo only."""
import csv
from datetime import date, timedelta
from decimal import Decimal
import json
import os
import secrets
from tempfile import NamedTemporaryFile

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from pilot import finance, store
from pilot.views import _owner
from . import jobs, retention
from .models import Membership, Workspace


def require_demo():
    if (getattr(settings, "DEMO_MODE", False) is not True
            or settings.ROOT_URLCONF != "enterprise.demo_urls"
            or settings.ALLOWED_HOSTS != ["127.0.0.1"]
            or getattr(settings, "SHARED_REHEARSAL", False)
            or os.environ.get("YAWN_ENV", "local") != "local"):
        raise ImproperlyConfigured("Fictional entry requires the isolated local demo.")


def study():
    require_demo()
    return (settings.STATE / "study-mode").is_file()


def _directory():
    directory = json.loads((settings.STATE / "demo-seats.json").read_bytes())
    if directory["lineage"] != retention.lineage():
        raise RuntimeError("Demo identities do not match this database.")
    return directory["seats"]


def _april_close(owner):
    """Replay a decision from original fictional cost rows, then a corrected close."""
    from datetime import datetime, timezone
    from . import invoice_review, native_review, parser, watch
    from .models import BudgetWatch

    folder = settings.ROOT / "evaluation" / "invoice94" / "example"
    raw = (folder / "cost.csv").read_bytes()
    issue = datetime(2025, 4, 9, tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    interim = b"\n".join(raw.splitlines()[:9]) + b"\n"
    changed = raw.replace(b",8000,", b",8100,", 1)
    final = b",7800,".join(changed.rsplit(b",8000,", 1))
    for at, data in ((issue, interim), (now, final)):
        state = watch.read(owner)
        report = parser.cost(data)
        change = native_review.inspect(report, state, native_review.prior_report(owner.workspace), at.date())
        native_review.accept(owner, state, report, dict(complete="yes", limit="250000",
                             corrected="yes" if change.get("correction") else ""), at)
        if at == issue:
            watch.change(owner, watch.read(owner)["version"], "note",
                         dict(note="Move optional batch work to next month.", decision="plan"), now=at)
    owner.workspace = store._workspace(owner, write=True)
    doc = parser.invoice((folder / "invoice.json").read_bytes(), "json")
    event, warning = invoice_review.source(owner, watch.read(owner), now)
    row = invoice_review.candidate(doc, event, warning, None, [], now)
    invoice_review.persist(owner, BudgetWatch.objects.get(workspace=owner.workspace), [], None, row,
                           dict(confirm="yes"), now)


def _orbit(seats):
    """Fresh local demo only. No invitation or membership on existing businesses."""
    from django.utils import timezone
    from . import watch, watch_input

    now = timezone.now()
    users = {}
    for role in ("owner", "reviewer"):
        address = f"{role}@orbit.test"
        password = secrets.token_urlsafe(24)
        users[role] = User.objects.create_user(address, address, password)
        seats[f"orbit-{role}"] = dict(address=address, password=password, role=role)
    for name, scope, limit, length, kind in (
        ("Orbit Production", "Inference", "180000", 14, "USD"),
        ("Orbit Research", "Training", "240000", 12, "USD"),
        ("Orbit Operations", "Assistants", "400000", 14, "credits"),
    ):
        workspace = Workspace.objects.create(name=name)
        for role, user in users.items():
            if kind == "credits" and role == "reviewer":
                continue
            member = Membership.objects.create(user=user, workspace=workspace, role=role)
            if role == "owner":
                owner = member
            if "seat" not in seats[f"orbit-{role}"]:
                seats[f"orbit-{role}"].update(seat=member.pk, workspace=workspace.pk)
        policy = watch_input.sample_policy(now.date()) | dict(scope=scope, kind=kind, limit=limit,
                                                             interval=60, synthetic=False)
        saved = watch.change(owner, 0, "save", policy, now=now)
        rows = watch_input.sample_rows(policy, now.date())[:length]
        accepted = watch.change(owner, saved["version"], "import", dict(rows=rows), now=now)
        if scope == "Inference":
            watch.change(owner, accepted["version"], "note", dict(note="Review the overnight batch.",
                         followup=now.date().isoformat()), now=now)


@transaction.atomic
def prepare():
    """Provision once, before serving. Missing seats or bills never trigger a refill."""
    require_demo()
    Session.objects.all().delete()
    if (settings.STATE / "initialized").exists() or User.objects.exists():
        _directory()
        return

    path = settings.STATE / "demo-seats.json"
    if path.exists():
        # A process may have stopped just before the first DB commit.
        _directory()
    seats = {}
    for slug, name, folder, files in (
        ("aster", "Aster Studio", "enterprise-v1", BILLS),
        ("birch", "Birch Works", "pilot", ("birch.csv", "birch.xlsx")),
        ("cedar", "Cedar Research", "", ()),
        ("juniper", "Juniper", "", ()),
    ):
        if slug == "juniper" and (study() or not (settings.ROOT / "evaluation/invoice94/example").is_dir()):
            continue
        if study():
            if slug == "birch":
                continue
            files = files[:1]
        workspace = Workspace.objects.create(name=name)
        for role in ("owner", "reviewer"):
            address = f"{role}@{slug}.test"
            password = secrets.token_urlsafe(24)
            user = User.objects.create_user(address, address, password)
            member = Membership.objects.create(user=user, workspace=workspace, role=role)
            if role == "owner":
                owner = member
            seats[f"{slug}-{role}"] = dict(address=address, password=password, seat=member.pk,
                                          workspace=workspace.pk, role=role)
        if slug == "juniper":
            _april_close(owner)
        # Only bundled, scope-matched fixtures are confirmed automatically.
        # Use the same isolated parser, hold checks, row policies and audit as uploads.
        for filename in files:
            source = settings.ROOT / "examples" / folder / filename
            workspace.refresh_from_db()
            job = jobs.enqueue(owner, workspace.generation, source.read_bytes(), source.suffix[1:])
            jobs.work_once()
            if jobs.lookup(owner, job.pk).state != "ready":
                raise RuntimeError("Could not verify a fictional bill. Check parser prerequisites.")
            jobs.accept(owner, job.pk)

    if not study():
        _orbit(seats)
    with NamedTemporaryFile(mode="w", dir=settings.STATE, delete=False) as temporary:
        json.dump(dict(lineage=retention.lineage(), seats=seats), temporary)
    os.replace(temporary.name, path)


PAIRS = {"12": "February to March", "23": "March to April", "13": "February to April"}
BILLS = ("previous.csv", "current.xlsx", "next.csv")


def _selected_bills(request, member, pair):
    """Resolve fictional slots only after seat authentication. Never substitute newer bills."""
    history = store.history(member)
    ids = []
    for slot in pair:
        name = BILLS[int(slot) - 1]
        source = settings.ROOT / "examples" / "enterprise-v1" / name
        expected = finance.parse(source.read_bytes(), source.suffix[1:])
        bill = next((r for r in history if r.data == expected), None)
        if not bill:
            messages.warning(request, "The sample bills have changed or were removed. Check the current workspace before comparing.")
            return redirect("/")
        ids.append(bill.pk)
    return redirect(f"/?earlier={ids[0]}&later={ids[1]}")


@require_GET
def choose(request):
    require_demo()
    pair = None if study() else request.GET.get("pair")
    seats = _directory()
    return render(request, "demo.html", {"study": study(), "has_cedar": "cedar-owner" in seats,
                                         "has_juniper": not study() and "juniper-owner" in seats,
                                         "has_orbit": not study() and "orbit-owner" in seats,
                                         "pair": pair, "pair_label": PAIRS.get(pair)})


@require_POST
def enter(request):
    require_demo()
    if request.user.is_authenticated or len(request.POST.getlist("seat")) != 1:
        raise PermissionDenied
    choices = {} if study() else {"cedar-monthly": "cedar-owner", "cedar-read-monthly": "cedar-reviewer"}
    if not study():
        choices.update({"cedar-desk": "cedar-owner", "cedar-read-desk": "cedar-reviewer"})
    if not study() and request.POST["seat"] == "aster-budget":
        choices["aster-budget"] = "aster-owner"
    monthly = choices.get(request.POST["seat"])
    bills = not study() and request.POST["seat"] == "aster-bills"
    identity = "aster-owner" if bills else monthly or request.POST["seat"]
    profile = _directory().get(identity)
    if not profile:
        raise PermissionDenied
    user = authenticate(request, username=profile["address"], password=profile["password"])
    if user and Membership.objects.filter(pk=profile["seat"], workspace_id=profile["workspace"],
                                          user=user, role=profile["role"]).exists():
        login(request, user)
        request.session["workspace"] = profile["workspace"]
        request.session["workspace_seat"] = profile["seat"]
        if identity.startswith("juniper-"):
            return redirect("/budget/invoice/")
        if identity.startswith("orbit-"):
            return redirect("/choose/")
        if monthly == "aster-owner":
            return redirect("/budget/?batch=1")
        if request.POST["seat"] in ("cedar-desk", "cedar-read-desk"):
            return redirect("/desk/")
        if monthly:
            return redirect("/budget/full/")
        if request.POST["seat"].startswith("cedar-"):
            return redirect("/budget/")
        if identity == "aster-owner" and not study():
            request.session["demo_practice"] = profile["workspace"]
        if bills:
            return redirect("/#finding")
        pair = request.POST.get("pair")
        if (not study() and request.POST["seat"] in ("aster-owner", "aster-reviewer")
                and pair in PAIRS and len(request.POST.getlist("pair")) == 1):
            member = Membership.objects.get(pk=profile["seat"], user=user, workspace_id=profile["workspace"])
            return _selected_bills(request, member, pair)
        return redirect("/")
    return render(request, "demo.html", {"unavailable": True}, status=403)


@login_required
@require_GET
def practice(request, held):
    """An optional fourth exercise. Never modify the three published fixtures."""
    require_demo()
    member = _owner(request)
    if study() or member.workspace_id != _directory()["aster-owner"]["workspace"]:
        raise PermissionDenied
    source = settings.ROOT / "examples/enterprise-v1/next.csv"
    header, *rows, total = csv.reader(source.read_text().splitlines())
    response = HttpResponse(content_type="text/csv")
    filename = "held.csv" if held else "corrected.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(header)
    for day, *charge in rows:
        writer.writerow([date.fromisoformat(day) + timedelta(days=28), *charge])
    if held:
        total[2] = str(Decimal(total[2]) + Decimal("0.01"))
    writer.writerow(total)
    return response


def aster_budget(member):
    require_demo()
    profile = _directory().get("aster-owner", {})
    return not study() and member.workspace_id == profile.get("workspace") and member.pk == profile.get("seat")


@transaction.atomic
def batch_example(member, state, now):
    """An explicit, disposable rehearsal. Never replace an existing budget."""
    from . import ops, watch
    if not aster_budget(member) or state["policy"] or ops.paused():
        raise PermissionDenied
    start = now.date() - timedelta(days=14)
    policy = dict(scope="Aster / compute", kind="USD", limit="310000", rate="", interval=60,
                  start=str(start), end=str(now.date()+timedelta(days=9)), threshold=90,
                  freshness=0, paused=False, synthetic=False, batch_example=True)
    saved = watch.change(member, state["version"], "save", policy, now=now)
    rows = [[str(start+timedelta(days=i)), "70000" if i == 13 else "10000"] for i in range(14)]
    saved = watch.change(member, saved["version"], "import", dict(rows=rows), now=now)
    watch.change(member, saved["version"], "workload",
                 dict(reference="Model evaluation", status="finished", confirm=True,
                      day=rows[-1][0], amount="60000"), now=now)


def cedar(member):
    require_demo()
    profile = _directory().get("cedar-owner", {})
    return not study() and member.workspace_id == profile.get("workspace") and member.pk == profile.get("seat")


def practice_terms(today, previous):
    start = today - timedelta(days=44 if previous else 14)
    return dict(scope="Cedar / compute", kind="USD", limit="180000", threshold=90,
                start=str(start), end=str(start + timedelta(days=29)), interval=1, freshness=0)


@login_required
@require_GET
def daily(request, stage):
    from django.utils import timezone
    from . import watch
    member = _owner(request)
    if not cedar(member):
        raise PermissionDenied
    policy = watch.read(member, history_limit=1)["policy"]
    expected = practice_terms(timezone.now().date(), stage == "close")
    if any(policy.get(k) != expected[k] for k in ("start", "end", "scope", "kind")):
        raise PermissionDenied
    start = date.fromisoformat(policy["start"])
    series = {"close": [5400]*30, "delayed": [4500]*7 + [8000]*5, "current": [4500]*7 + [8000]*7}
    response = HttpResponse(content_type="text/csv",
                            headers={"Content-Disposition": f'attachment; filename="cedar-{stage}.csv"'})
    writer = csv.writer(response, lineterminator="\n")
    writer.writerow(["date", "scope", "unit", "amount"])
    for offset, value in enumerate(series[stage]):
        writer.writerow([start + timedelta(days=offset), expected["scope"], "USD", value])
    return response


@login_required
@require_GET
def cost_example(request, name):
    """A matched pair for the disposable Cedar exercise only."""
    if not cedar(_owner(request)) or name not in ("cur", "statement"):
        raise PermissionDenied
    filename = name + ".csv"
    sample = settings.ROOT / "evaluation/native93/example" / filename
    return HttpResponse(sample.read_bytes(), content_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@login_required
@require_GET
def invoice_example(request, name):
    if name in ("march", "april", "may"):
        if not cedar(_owner(request)):
            raise PermissionDenied
        from evaluation.review98.cedar import documents
        from evaluation.files97.verify import pack
        return HttpResponse(pack(documents(name)), content_type="application/octet-stream",
                            headers={"Content-Disposition": 'attachment; filename="delivery.bin"'})
    azure = name in ("azure.csv", "azure.json", "openai.json", "claude.json")
    full = name in ("azure-full.csv", "aws-full.csv", "april.zip")
    if not cedar(_owner(request)) or not (full or azure or name in ("cost.csv", "invoice.json")):
        raise PermissionDenied
    if name == "april.zip":
        from io import BytesIO
        import zipfile
        output = BytesIO()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("april.csv", (settings.ROOT / "evaluation/full96/example/aws-full.csv").read_bytes())
        return HttpResponse(output.getvalue(), content_type="application/zip",
                            headers={"Content-Disposition": 'attachment; filename="april.zip"'})
    raw = (settings.ROOT / "evaluation" / ("full96" if full else "multi95" if azure else "invoice94") / "example" / name).read_bytes()
    return HttpResponse(raw, content_type="application/octet-stream",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})
