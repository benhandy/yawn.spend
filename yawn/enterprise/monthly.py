"""Independent Azure register. This is not a source of live budget events."""
from datetime import date, timedelta
from evidence.ingest import check, money, display
from . import azure_invoice
from .invoice_history import signed


def evaluate(pair, records, today):
    doc, report = pair["doc"], pair["report"]
    check(doc["rule"] == azure_invoice.RULE and doc["end"] < str(today),
          "Wait for the invoice month to close.")
    delta = azure_invoice.match(doc, report)
    previous = None
    for item in records:
        old = item["doc"]
        check(old["payer"] == doc["payer"] and old["profile"] == doc["profile"],
              "This register belongs to another Azure account or billing profile. Use a separate workspace.")
        check(old["ref"] != doc["ref"] or old["start"] == doc["start"],
              "This invoice ID is already recorded against another month.")
        if old["start"] == doc["start"]:
            previous = item
    if previous:
        check(previous["doc"]["ref"] == doc["ref"] and
              all(previous["report"][k] == report[k] for k in ("subscription", "service")),
              "Keep different invoices, subscriptions and meter categories separate.")
        def charges(source):
            return {(r["day"], r["meter"]): r["amount"] for r in source["lines"]}
        old, new = charges(previous["report"]), charges(report)
        check(old.keys() == new.keys(), "The corrected file changes the meters. Review that scope separately.")
        check(old != new or any(previous["doc"][k] != doc[k] for k in ("before", "tax", "total")),
              "This review is already saved.")
    return dict(doc=doc, report=report, delta=delta, version=previous["version"]+1 if previous else 1)


def change(records, row):
    end = str(date.fromisoformat(row["doc"]["start"]) - timedelta(days=1))
    previous = next((r for r in reversed(records) if r["doc"]["end"] == end), None)
    if not previous:
        return
    def scope(item):
        r = item["report"]
        return (item["doc"]["rule"], r["payer"], r["profile"], r["subscription"],
                r["service"], {line["meter"] for line in r["lines"]})
    if scope(previous) == scope(row):
        a, b = previous["report"], row["report"]
        return dict(start=a["start"], ref=a["ref"], version=previous["version"], cost=a["cost"],
                    difference=signed(money(b["cost"], aggregate=True) - money(a["cost"], aggregate=True)),
                    days=(a["end"][-2:], b["end"][-2:]))


def brief(row, prior):
    d, r = row["doc"], row["report"]
    lines = ["yawn.spend · Microsoft Azure · monthly review · USD",
             f"{d['start']} through {d['end']} · {d['ref']} · v{row['version']} · {row['saved']}",
             f"Billing account {d['payer']} · profile {d['profile']} · subscription {r['subscription']}",
             f"properties.subTotal {d['before']} + taxAmount {d['tax']} = totalAmount {d['total']}",
             f"{r['service']} · costInBillingCurrency {r['cost']}",
             f"Invoice before tax minus exported charges {row['delta']}",
             "Check other services, subscriptions and rates. Equal totals do not prove completeness.",
             "No assertion of authenticity, payment, daily attribution, AI share or forecast performance.",
             "Invoice JSON SHA-256 " + d["digest"], "Actual costs CSV SHA-256 " + r["digest"]]
    if prior:
        lines.append(f"Prior {prior['start']} · {prior['ref']} v{prior['version']} · {prior['cost']} USD "
                     f"· change {prior['difference']} USD over {prior['days'][0]} vs {prior['days'][1]} days")
    return "\n".join(lines + ["Row {number} · {day} · meter {meter} · USD {amount}".format(**line)
                              for line in r["lines"]]) + "\n"
