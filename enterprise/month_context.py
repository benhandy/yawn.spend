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
        context.update(event=state["version"], policy=policy, coverage=coverage, caution=warning)
        if coverage["current"] and not warning and not policy.get("paused"):
            context["forecast"] = state.get("result")
    plan = AgentPlan.objects.filter(workspace=seat.workspace).first()
    if plan:
        r = calculate(plan.inputs, plan.growth)
        context.update(capacity=r, example=plan.example, basis=basis(r["through"], r["end"], now.date()),
                       recent=(now.date()-r["through"]).days == 1 and r["end"] >= now.date())
    return context


def note(context):
    """Bounded point-in-time appendix. No allocation to the closed month."""
    policy, forecast = context.get("policy"), context.get("forecast")
    lines = []
    if policy:
        lines.append(f"Separate monitor · {policy['scope']} · {policy['start']} – {policy['end']} UTC · "
                     f"limit {policy['limit']} {policy['kind']} · event {context['event']}")
        if forecast:
            lines.append(f"{forecast['headline']} · through {forecast['through']}. Estimates can change.")
            if forecast.get("planned"):
                lines.append(f"Scheduled minimums add {forecast['plan_lift']} above usage alone.")
        else:
            lines.append("Current forecast unavailable. Check the separate daily evidence.")
    capacity = context.get("capacity")
    if capacity:
        lines.append("Separate agent scenario · " + context["basis"])
        if context["recent"]:
            lines.append(f"{capacity['remaining']} credits through {capacity['end']} · "
                         f"about {capacity['tasks_left']} tasks at the observed average.")
    return "\n".join(lines)
