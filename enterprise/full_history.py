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


def replacement(old, new):
    check(all(old[k] == new[k] for k in ("provider", "ref", "payer", "profile", "seller", "version")),
          "Different invoice or billing identity. Keep separate sources in different workspaces.")
    check(old["coverage"] == new["coverage"],
          "The correction changes accounts, services or observed meter days. Verify the original scope first.")
    check(old["fingerprint"] != new["fingerprint"], "These charges are already saved, even if the order changed.")


def compare_invoice(report, doc):
    check(report["comparable"], "Keep this observation separate from the invoice.")
    if report["provider"] == "Azure":
        check(doc["rule"] == azure_invoice.RULE, "Choose a Microsoft invoice.")
        return azure_invoice.match(doc, dict(report, cost=report["total"]))
    check(doc["rule"] == invoice_math.RULE and doc["payer"] == report["payer"] and
          doc["ref"] == report["ref"] and doc["start"] == report["start"] and doc["end"] == report["end"]
          and (not report["seller"] or report["seller"] == doc["issuer"]),
          "Check the AWS issuer, payer, invoice and month.")
    return display(money(doc["before"]) - money(report["total"], aggregate=True))


def trend(report, prior):
    if not prior:
        return
    old = prior.summary
    if (old["end"] != str(date.fromisoformat(report["start"]) - timedelta(days=1)) or
            any(report[k] != old[k] for k in ("payer", "profile", "seller", "version", "provider"))):
        return
    a, b = ({group_key(g): g["amount"] for g in r["groups"]} for r in (old, report))
    result = dict(previous=prior.pk, month=old["start"], added=sorted(b.keys()-a.keys()),
                  missing=sorted(a.keys()-b.keys()), days=[old["end"][-2:], report["end"][-2:]])
    if (not result["added"] and not result["missing"] and old["comparable"] and report["comparable"]
            and old["meters"] == report["meters"]):
        result["change"] = signed(money(report["ai"], aggregate=True)-money(old["ai"], aggregate=True))
    return result


def page_rows(block):
    return json.loads(zlib.decompress(base64.b64decode(block)))


def brief(row, movement):
    r = row.summary
    lines = [f"yawn.spend · {r['provider']} · {r['start']} through {r['end']} · USD · review {row.pk} v{row.revision}",
             f"Invoice {r['ref']} · billing account {r['payer']} · profile {r['profile'] or '—'}",
             f"Reported rows {r['count']} · signed sum {r['total']}",
             f"Direct AI usage {r['ai']} · infrastructure {r['other']} · unclassified usage {r['unknown']}",
             f"Separate postings {r['exceptions']} · signed sum {r['exception']}",
             f"Check {r['gaps']} incomplete usage series and any unclassified or separate charges.",
             "Direct labels only. No inference of full coverage, payment, AI share of infrastructure or savings.",
             "File SHA-256 " + r["digest"] + " · " + r["version"]]
    if row.invoice:
        d = row.invoice
        lines += [f"Invoice before tax {d['before']} + tax {d['tax']} = {d['total']}",
                  "Pretax less report " + compare_invoice(r, d) + " · check coverage and contract rates.",
                  "Invoice SHA-256 " + d["digest"]]
    if movement and "change" in movement:
        lines.append(f"Direct AI change from review {movement['previous']} · {movement['change']} USD "
                     f"({movement['days'][0]} vs {movement['days'][1]} days)")
    for g in r["groups"]:
        lines.append(f"{g['account']} · {g['service']} · {g['kind']} · {g['category']} · "
                     f"{g['count']} rows · USD {g['amount']}")
    return "\n".join(lines) + "\n"
