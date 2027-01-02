"""Group local updates without rewriting issuance or acknowledgement."""


def threads(history):
    """Newest first, within the caller's bounded, owner-visible history."""
    groups = []
    active = {}
    previous = None
    for event in reversed(history):
        status = event["result"].get("status")
        corrected = event["notice"].startswith("Corrected evidence")
        if (status in {None, "closed", "paused"} or corrected
                or event["action"] in {"ack", "save", "archive"}):
            active.clear()
        if status == "over":
            active.pop("projected", None)
        # Keep data availability separate from financial risk. A cleared hold
        # belongs with the gap, never with an unrelated projection.
        channel = status if status in {"projected", "stale", "missing"} else None
        if status == "watch" and previous in {"stale", "missing"}:
            channel = previous
        previous = status
        if not event["notice"]:
            continue
        if corrected or not channel:
            groups.append([event])
        else:
            if channel not in active:
                active[channel] = []
                groups.append(active[channel])
            active[channel].append(event)
    return sorted((group[::-1] for group in groups), key=lambda group: group[0]["version"], reverse=True)
