"""Owner-entered evidence and a shared, current workload scenario."""
from datetime import datetime, timezone
import secrets

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from pilot import store
from pilot.views import _context, _issue, _read
from . import ops
from .agent_math import ASTER, aster_rows, calculate
from .agent_sensitivity import basis, stress
from .models import AgentPlan


def day(label):
    return forms.DateField(label=label, input_formats=["%Y-%m-%d"],
                           widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))


def quantity(label, *, price=False):
    places = 9 if price else 6
    return forms.RegexField(
        label=label, required=not price, regex=rf"^[0-9]{{1,12}}(?:\.[0-9]{{1,{places}}})?\Z",
        widget=forms.TextInput(attrs={"inputmode": "decimal"}),
        error_messages={"invalid": f"Use up to 12 digits and {places} decimal places, without commas."},
    )


class Evidence(forms.Form):
    pool = forms.CharField(label="Provider and task", max_length=80,
                           widget=forms.TextInput(attrs={"placeholder": "South · Inbox triage"}))
    source = forms.CharField(label="Contract and activity log references", max_length=120,
                             widget=forms.TextInput(attrs={"placeholder": "S-04 contract + T-04 task log"}))
    start = day("Cycle starts")
    end = day("Cycle ends")
    allowance = quantity("Included credits")
    price = quantity("USD per excess credit (optional)", price=True)
    through = day("Last complete UTC day")
    used = quantity("Credits consumed")
    completed = forms.RegexField(
        label="Tasks completed", regex=r"^[1-9][0-9]{0,11}\Z",
        widget=forms.TextInput(attrs={"inputmode": "numeric"}),
        error_messages={"invalid": "Enter a positive whole count of up to 12 digits."},
    )
    matched = forms.BooleanField(
        label="The log covers every day from cycle start through the last complete day. "
              "All credits and completed tasks belong to this one workload.",
        error_messages={"required": "Confirm matching coverage. Fill gaps in the log first."},
    )

    def clean(self):
        data = super().clean()
        if all(k in data for k in ("start", "through", "end")):
            if not data["start"] <= data["through"] < data["end"]:
                self.add_error("through", "Include at least one complete day and leave a day to forecast.")
            elif (data["end"] - data["start"]).days > 365:
                self.add_error("end", "Use one cycle of at most 366 days.")
        for key in ("allowance", "used"):
            if key in data and not data[key].strip("0."):
                self.add_error(key, "Enter a positive amount to estimate comparable tasks.")
        return data

    def inputs(self):
        return {key: value.isoformat() if key in ("start", "through", "end") else value
                for key, value in self.cleaned_data.items() if key != "matched"}


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def planner(request):
    seat = store.member(request.user, request.session)
    posting = request.method == "POST"
    workspace = store._workspace(seat, write=posting)
    seat.workspace = workspace
    context = _context(seat, [])
    saved = AgentPlan.objects.filter(workspace=workspace).first()
    context["saved"] = saved
    inputs, growth, example = None, 0, False
    status = 200

    if posting:
        if seat.role != "owner":
            raise PermissionDenied
        action = request.POST.get("action")
        try:
            generation, payload = _read(request, seat, "capacity")
            if (payload["seat"] != seat.pk or len(request.POST.getlist("action")) != 1
                    or len(request.POST.getlist("token")) != 1):
                raise store.Conflict
            if action == "preview":
                form = Evidence(request.POST)
                if form.is_valid() and all(len(request.POST.getlist(k)) <= 1 for k in form.fields):
                    inputs = form.inputs()
                else:
                    context.update(form=form, error="Check the entries below. Use one value per field.")
                    status = 422
            elif action in ("save", "compare") and payload["inputs"]:
                inputs, example = payload["inputs"], payload["example"]
                raw = request.POST.getlist("growth")
                if len(raw) != 1 or raw[0] not in {str(i) for i in range(-100, 101, 5)}:
                    raise store.Conflict
                growth = int(raw[0])
                if action == "save":
                    store._advance(workspace, generation)
                    AgentPlan.objects.update_or_create(workspace=workspace, defaults={
                        "inputs": inputs, "growth": growth, "example": example,
                    })
                    ops.audit(seat, "capacity.saved")
                    messages.success(request, "Capacity plan saved. Reviewers can now see this scenario.")
                    return redirect("/capacity/")
            else:
                raise store.Conflict
        except store.Conflict:
            context.update(error="This preview expired or changed. Reopen capacity before continuing.",
                           expired=True)
            status = 409
    elif request.GET.get("example") == "aster":
        inputs, example = ASTER, True
    elif saved and not (context["owner"] and "new" in request.GET):
        inputs, growth, example = saved.inputs, saved.growth, saved.example
        context["reopened"] = True
        ops.audit(seat, "capacity.read")

    if context["owner"]:
        context.setdefault("form", Evidence(initial=inputs))
        context["token"] = _issue(request, seat, "capacity", {
            "seat": seat.pk, "inputs": inputs, "example": example,
        })
    if inputs:
        report = calculate(inputs, growth)
        projections = {str(i): calculate(inputs, i)["scenario"] for i in range(-100, 101, 5)}
        highest = next((i for i in reversed(projections) if projections[i]["fits"]), None)
        risk = stress(inputs, projections)
        context.update(
            stress=risk, pressure=projections[str(growth)],
            stress_fit=projections.get(risk["highest"]),
            basis=basis(report["through"], report["end"], datetime.now(timezone.utc).date()),
            inputs=inputs, report=report, example=example, growth=growth,
            log=aster_rows() if example else None, nonce=secrets.token_urlsafe(24),
            projections=projections, highest=highest, fit=projections.get(highest),
            saved_growth=f"{saved.growth:+d}%" if saved and saved.growth else "0%",
        )
    response = render(request, "agent.html", context, status=status)
    if inputs:
        response.progress_nonce = context["nonce"]
    return response
