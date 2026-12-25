"""Group local projection updates without rewriting issuance or acknowledgement."""


def threads(history):
    """Newest first, within the caller's bounded, owner-visible history."""
    groups = []
    current = None
    for event in reversed(history):
        status = event["result"].get("status")
        if (status not in {"projected", "threshold", "watch", "stale"}
                or event["action"] in {"ack", "save", "archive"}
                or event["notice"].startswith("Corrected evidence")):
            current = None
        if not event["notice"]:
            continue
        # A hold is a separate incident. Keep the underlying projection thread
        # across it, never the estimate or a prior acknowledgement.
        if status != "projected" or event["notice"].startswith("Corrected evidence"):
            groups.append([event])
        elif current is None:
            current = [event]
            groups.append(current)
        else:
            current.append(event)
    return sorted((group[::-1] for group in groups), key=lambda group: group[0]["version"], reverse=True)
