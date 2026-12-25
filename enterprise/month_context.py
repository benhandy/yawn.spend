"""Same workspace, separate scopes. Never project a cost delivery into a watch."""
from django.utils import timezone
from . import ingest, monitor, watch
from .agent_math import calculate
from .agent_sensitivity import basis
from .models import AgentPlan


def outlook(seat, owner):
    now = timezone.now()
    state = watch.read(seat, history_limit=1)
    policy = state.get("policy")
    context = {}
    if policy:
        coverage, warning, _ = monitor.signals(state, ingest.read(seat, now=now), now, owner)
        context.update(policy=policy, coverage=coverage, caution=warning)
        if coverage["current"] and not warning and not policy.get("paused"):
            context["forecast"] = state.get("result")
    plan = AgentPlan.objects.filter(workspace=seat.workspace).first()
    if plan:
        r = calculate(plan.inputs, plan.growth)
        context.update(capacity=r, example=plan.example, basis=basis(r["through"], r["end"], now.date()),
                       recent=(now.date()-r["through"]).days == 1 and r["end"] >= now.date())
    return context
