"""Trace a checked bill back to a saved owner decision without replaying a forecast."""
from datetime import timezone

from . import issued, watch_math, watch_report
from .templatetags.ledger import amount as grouped

LIMIT = "Check the action with the workload owner. These figures cannot prove it happened or caused savings."


def _stamp(event):
    return f"{event.at.astimezone(timezone.utc):%Y-%m-%d %H:%M} UTC · revision {event.pk}"


def _signed(value):
    return ("+" if value > 0 else "−" if value < 0 else "") + watch_math._usd(abs(value))


def _same_source(events, note, report):
    if not report:
        return not note.snapshot.get("native")
    original = events.filter(pk__lt=note.pk, action="import").last()
    source = original.snapshot.get("cost_report") if original else None
    return (source and source["digest"] == note.snapshot.get("native")
            and all(source.get(k) == report.get(k) for k in ("label", "schema", "profile", "rule"))
            and all(not source.get(k) or source[k] == report.get(k) for k in ("invoice", "seller", "entity")))


def review(events, state, report, *, statement=None, invoice=None):
    """Called only for a current, bound check inside its workspace lock."""
    if not state.get("note"):
        return None
    policy = state["policy"]
    events, _, closed, forecasts = issued.cycle_history(events, state)
    if not closed:
        return None
    note = events.filter(action="note", pk__lt=closed.pk, at__date__range=(policy["start"], policy["end"])).last()
    if not note:
        return None
    saved = note.snapshot
    if any(saved["policy"].get(k) != policy.get(k) for k in ("scope", "start", "end", "kind", "synthetic")):
        return None
    title = f"{watch_report.stage(saved)} · {_stamp(note)}"
    if saved.get("followup"):
        title += f" · Review due {saved['followup']}"
    result = dict(title=title, note=saved["note"], rows=[], detail=[], limit=LIMIT, boundary="",
                  summary="No eligible outlook accompanied this decision. Later forecasts stay separate.")
    event = forecasts.filter(pk__lt=note.pk).last()
    if (not event or event.at > note.at or saved["policy"].get("paused")
            or any(event.snapshot.get(k) != saved.get(k) for k in ("policy", "rows", "result", "native"))):
        return result
    if saved.get("note_coverage") != "current":
        result["summary"] = "Current coverage was not confirmed at this decision. No outlook compared."
        return result
    if not _same_source(events, note, report):
        result["summary"] = "The source identity changed. Check the original export before comparing this decision."
        return result
    issue = issued._issue(event, "Decision outlook")
    result.update(explain(issue, state["rows"], note.at.astimezone(timezone.utc).date()))
    if invoice:
        doc = invoice["doc"]
        result["rows"].extend([
            ("Pretax difference", "USD " + grouped(invoice["delta"])),
            ("Invoice tax", "USD " + grouped(doc["tax"])),
            (f"Invoice {doc['ref']} v{invoice['version']}", "USD " + grouped(doc["total"])),
        ])
        result["boundary"] = ("The invoice can include other services. Check adjustments and discounts "
                              "against the itemized bill. Tax and the pretax difference are outside forecast error.")
    else:
        part = statement["statement"]
        delta = statement["difference"]
        result["rows"].extend([
            ("Statement difference", "USD " + grouped(delta if delta.startswith("-") or delta == "0" else "+" + delta)),
            (f"Statement {part['document']}", "USD " + grouped(part["total"])),
        ])
        result["boundary"] = "The statement difference is separate from forecast error. Check daily charges and rates."
    return result


def explain(issue, rows, decision_date):
    score = issued._outcome(issue, rows)
    delta = score["close"] - issue["outlook"]
    direction = "above" if delta > 0 else "below"
    amount = watch_math._usd
    summary = (f"Recorded usage closed {amount(abs(delta))} {direction} the outlook at that decision."
               if delta else "Recorded usage matched the outlook at that decision.")
    through = issue["through"]
    detail = [f"Issued {issue['at']:%Y-%m-%d %H:%M} UTC · revision {issue['version']} · {issue['method']}.",
              f"{amount(sum(issue['observed']))} recorded through {through} · limit {amount(issue['limit'])}."]
    if issue["delayed"]:
        detail.append("Reporting was behind when this outlook was issued.")
    if issue["at"].date() < decision_date:
        detail.append("This outlook predates the decision. Check the evidence cutoff.")
    if (issue["outlook"] * 100).denominator != 1:
        detail.append(f"Rounded for display. Exact outlook in USD · {issue['outlook']}.")
    days = score["revised_days"]
    return dict(summary=summary, detail=detail, rows=[
        ("Outlook at decision", amount(issue["outlook"])),
        (f"Corrections through {through} ({days} day{'s' if days != 1 else ''})", _signed(score["correction"])),
        ("Later days versus forecast", _signed(score["remaining"])),
        ("Recorded usage at close", amount(score["close"])),
    ])

def brief(review):
    if not review:
        return ["No owner decision recorded before close within this cycle."]
    return ["Last decision before close", review["title"], f"Owner note · {review['note']}",
            review["summary"], *review["detail"], *(f"{k} · {v}" for k, v in review["rows"]),
            review["boundary"], review["limit"]]
