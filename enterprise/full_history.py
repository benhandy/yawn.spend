"""Versioned monthly observations. No changes to forecasts, alarms or Spending."""
import base64
from datetime import date, timedelta
import json
import zlib

from evidence.ingest import check, display, money
from . import azure_invoice, invoice_math
from .invoice_history import signed


def group_key(g):
    return g["account"], g["service"], g["kind"], g["category"]


def restores_intervals(old, new):
    return old.get("interval_gaps") and not new.get("interval_gaps") and old["provider"] == "AWS"


def replacement(old, new):
    check(all(old[k] == new[k] for k in ("provider", "ref", "payer", "profile", "seller", "version")),
          "Different invoice or billing identity. Keep separate sources in different workspaces.")
    check(old["ref"], "EA files lack an invoice and cost basis. Keep the saved observation unchanged.")
    if old.get("manifest"):
        check(new.get("manifest"), "Use the complete corrected delivery with its new manifest.")
        check(old["manifest"]["run"] != new["manifest"]["run"],
              "This run is already saved. Request a new delivery ID for corrected charges.")
    check(old["coverage"] == new["coverage"],
          "The correction changes accounts, services or observed meter days. Verify the original scope first.")
    check(old["fingerprint"] != new["fingerprint"] or restores_intervals(old, new), "These charges are already saved, even if the order changed.")


def require_identity(report):
    # The raw ledger can still be inspected for its reported label sums. A
    # contradictory provider must never become a workspace finding or pairing.
    row = report.get("namespace_conflict")
    check(not row, f"Row {row} conflicts with the Azure OpenAI resource provider. Check the meter and resource ID.")


def pairing_limit(report):
    if report["provider"] == "Azure EA":
        return "The EA layout cannot establish actual cost or an invoice ID. Use an MCA ActualCost export."
    reasons = []
    if report["gaps"]:
        days = report.get("missing_days", [])
        dates = ", ".join(f"{report['start'][:8]}{day:02}" for day in days)
        reasons.append(f"Missing rows in {report['gaps']} usage series" + (f" · {dates}" if dates else "") +
                       ". Check export dates and filters. No zeros assumed.")
    if report.get("interval_gaps"):
        reasons.append(f"Uncovered UTC intervals near {coordinate(report, report['interval_row'])}. "
                       "Check the original AWS delivery. No zero usage assumed.")
    if report["exceptions"]:
        kinds = sorted({g["kind"] for g in report["groups"] if g["category"] == "exception"})
        reasons.append("Separate postings need review · " + ", ".join(kinds) + ".")
    if report["multi"]:
        reasons.append("Linked accounts require consolidated billing evidence.")
    return " ".join(reasons)


def compare_invoice(report, doc):
    require_identity(report)
    if not report["comparable"]:
        raise ValueError(pairing_limit(report) or "Keep this observation separate from the invoice.")
    if report["provider"] == "Azure":
        check(doc["rule"] == azure_invoice.RULE, "Choose a Microsoft invoice.")
        return azure_invoice.match(doc, dict(report, cost=report["total"]))
    check(doc["rule"] == invoice_math.RULE and doc["payer"] == report["payer"] and
          doc["ref"] == report["ref"] and doc["start"] == report["start"] and doc["end"] == report["end"]
          and (not report["seller"] or report["seller"] == doc["issuer"]),
          "Check the AWS issuer, payer, invoice and month.")
    return display(money(doc["before"]) - money(report["total"], aggregate=True))


def reconciliation(report, doc):
    """Only explain components observed on the same charge basis."""
    if not report["ref"]:
        return
    if doc:
        gap = compare_invoice(report, doc)
        gross = money(doc["total"]) - money(report["total"], aggregate=True)
        tax = money(doc["tax"])
        check(display(gross - tax) == gap, "Invoice arithmetic differs. Check the original amounts.")
        return dict(including_tax=signed(gross), tax=signed(tax), residual=signed(gross - tax))
    if not report["exceptions"]:
        return
    amounts = {}
    for g in report["groups"]:
        if g["category"] == "exception":
            token = g["amount"]
            value = money(token.removeprefix("-"), aggregate=True)
            amounts[g["kind"]] = amounts.get(g["kind"], 0) + (-value if token.startswith("-") else value)
    usage = sum(money(report[k], aggregate=True) for k in ("ai", "other", "unknown"))
    extras = sum(amounts.values())
    check(display(extras) == report["exception"] and display(usage + extras) == report["total"],
          "The posting breakdown differs. Check the original rows.")
    return dict(usage=display(usage), postings=[(kind, signed(total)) for kind, total in sorted(amounts.items())])


def reconciliation_lines(report, doc):
    # Never rewrite the calculation checksum of a previously saved review.
    details = reconciliation(report, doc) if report.get("reconciliation_version") == 1 else None
    if not details:
        return []
    if doc:
        return [f"Invoice including tax less recorded charges · {details['including_tax']} USD",
                f"Explained by invoice tax · {details['tax']} USD",
                f"Unexplained before tax · {details['residual']} USD. No savings inferred."]
    return ["Usage excluding separate postings · " + details["usage"] + " USD",
            "Separate postings already included once in recorded charges · USD"] + [
        f"{kind} · {total}" for kind, total in details["postings"]]


def trend(report, prior):
    if not prior or not report["ref"]:
        return
    require_identity(report)
    old = prior.summary
    require_identity(old)
    if (old["end"] != str(date.fromisoformat(report["start"]) - timedelta(days=1)) or
            any(report[k] != old[k] for k in ("payer", "profile", "seller", "version", "provider"))):
        return
    a, b = ({group_key(g): g["amount"] for g in r["groups"]} for r in (old, report))
    result = dict(previous=prior.pk, month=old["start"], added=sorted(b.keys()-a.keys()),
                  missing=sorted(a.keys()-b.keys()), days=[old["end"][-2:], report["end"][-2:]])
    if (not result["added"] and not result["missing"] and old["comparable"] and report["comparable"]
            and old["meters"] == report["meters"]):
        result["change"] = signed(money(report["ai"], aggregate=True)-money(old["ai"], aggregate=True))
        deltas = {k: money(b[k], aggregate=True) - money(a[k], aggregate=True) for k in b}
        result["changes"] = [dict(account=k[0], service=k[1], delta=signed(deltas[k]))
                             for k in sorted(deltas, key=lambda k: -abs(deltas[k])) if deltas[k]][:3]
    return result


def page_rows(block):
    return json.loads(zlib.decompress(base64.b64decode(block)))


def coordinate(report, number):
    for part in report.get("sources", []):
        if part["first"] <= number < part["first"] + part["count"]:
            return f"{part['name']} · CSV row {number - part['first'] + 2}"
    return f"CSV row {number}"


def brief(row, movement, story=None, prior=None, business="", note=""):
    r = row.summary
    require_identity(r)
    lines = [f"yawn.spend · {r['provider']} · {r['start']} through {r['end']} · USD · review {row.pk} v{row.revision}",
             f"Invoice {r['ref']} · billing account {r['payer']} · profile {r['profile'] or '—'}",
             f"Reported rows {r['count']} · signed sum {r['total']}",
             f"Direct AI usage {r['ai']} · infrastructure {r['other']} · unclassified usage {r['unknown']}",
             f"Separate postings {r['exceptions']} · signed sum {r['exception']}",

             "Direct labels only. No inference of full coverage, payment, AI share of infrastructure or savings.",
             "Submission SHA-256 " + r["digest"] + " · " + r["version"]]
    sources = ["", "Evidence", lines.pop()]
    if not r["ref"]:
        lines[1] = f"EA enrollment {r['payer']} · cost basis unverified · no invoice ID"
        lines[3] = f"Infrastructure {r['other']} · unclassified {r['unknown']} · AI attribution unavailable"
        lines.append("Actual and amortized files share this layout. Do not interpret as an invoice.")
    if r.get("manifest"):
        manifest = r["manifest"]
        sources.append(f"All {len(r['sources'])} listed parts supplied · {manifest.get('name', 'manifest')} · run {manifest['run']} · "
                     f"manifest SHA-256 {manifest['digest']}")
        if manifest.get("format") == "CUR 2.0":
            sources.append(f"AWS CUR 2.0 · {manifest['rows']} rows checked against the execution manifest. "
                           "Verify projection and filters with the billing owner.")
        sources.append("Names and controls do not authenticate a run or establish full billing coverage.")
    else:
        sources.append("No delivery manifest. Check whether the export was split or filtered.")
    for source in r.get("sources", []):
        sources.append(f"{source['name']} · {source['encoding']} {source['member']} · {source['count']} rows · "
                     f"SHA-256 {source['digest']}")
    if r.get("measured_rows"):
        lines.append(f"Quantity × effective USD price agrees on {r['measured_rows']} direct AI rows. "
                     "Inspect the units on each source row before comparing usage.")
    if r["unknown"] != "0":
        lines.append(f"Investigate USD {r['unknown']} of unclassified usage before estimating AI share.")
    if r["gaps"] or r.get("interval_gaps"):
        lines.append(pairing_limit(r))
    if r.get("overlapping_rows"):
        lines.append("Concurrent AWS intervals · distinct line IDs retained. Check overlapping usage separately.")
    if r["exceptions"]:
        lines.append("Inspect the individual postings below. Their signed sum can conceal offsets.")
    if row.invoice:
        d = row.invoice
        lines += [f"Invoice before tax {d['before']} + tax {d['tax']} = {d['total']}",
                  "Pretax less report " + compare_invoice(r, d) + " USD"]
        if d.get("filename"):
            sources.append("Invoice file " + d["filename"])
        sources.append("Invoice SHA-256 " + d["digest"])
        if d.get("gzip_digest"):
            sources.append("GZIP SHA-256 " + d["gzip_digest"])
        if compare_invoice(r, d) != "0":
            lines.append("Check invoice coverage, other services and contract rates before attributing the difference.")
    else:
        lines.append("No invoice checked for this revision.")
    lines.extend(reconciliation_lines(r, row.invoice))
    if movement and "change" in movement and (not story or "change" in story["lookup"]):
        lines.append(f"Direct AI change from review {movement['previous']} · {movement['change']} USD "
                     f"({movement['days'][0]} vs {movement['days'][1]} days)")
        if movement["changes"]:
            lines.append("Largest changes across all services")
        for item in movement["changes"]:
            lines.append(f"{item['account']} · {item['service']} · {item['delta']} USD")
    labels = dict(ai="direct AI", other="infrastructure", unknown="unclassified", exception="separate posting")
    lines.append("")
    lines.append("Source groups · first CSV row shown including header")
    for g in r["groups"]:
        lines.append(f"{coordinate(r, g['first'])} · {g['account']} · {g['service']} · {g['kind']} · {labels[g['category']]} · "
                     f"{g['count']} rows · USD {g['amount']}")
    if story:
        from .month_story import summary
        lines.insert(0, f"{business} · Fictional data only · Saved {row.saved.isoformat()}")
        lines.insert(2, summary(story))
        if note:
            lines.insert(3, note + "\n")
        if "absent" in story["lookup"]:
            lines = [x.replace("Direct AI usage 0 ·", "Direct AI unknown ·") for x in lines]
        if prior and "change" in story["lookup"]:
            lines.insert(3, f"Prior direct AI · {prior.summary['start']} – {prior.summary['end']} · "
                         f"{prior.summary['ai']} USD · v{prior.revision}. Totals cannot isolate price from volume.")
        if prior:
            sources.append(f"Comparison basis · review {prior.pk} v{prior.revision} · {prior.summary['digest']}")
            for part in prior.summary.get("sources", []):
                sources.append(f"{part['name']} · SHA-256 {part['digest']}")
    return "\n".join(lines + sources) + "\n"
