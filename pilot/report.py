"""A text handoff with export-local provider numbers and exact source coordinates."""


def render_brief(revisions, review):
    unit = revisions[0].data["currency"]
    lines = ["yawn.spend   /   AI Spend Intelligence", "", f"Billing review · {unit}", ""]
    for i, revision in enumerate(revisions, 1):
        p = revision.data
        check = (f"matches printed total on row {p['control']}" if p["checked"]
                 else "reported charges only, no printed total")
        lines += [f"{i}. {p['start']} to {p['end']}  ·  {p['format']}  ·  revision {revision.version}",
                  f"   {unit} {p['total']}  ·  {check}"]
        if source := p.get("resolution"):
            if source.get("groups"):
                for group in source["groups"]:
                    numbers = ", ".join(map(str, group["numbers"]))
                    label = "posting" if group["count"] == 1 else "postings"
                    lines.append(f"   Prior {source['format']} rows {numbers} → current row {group['row']}."
                                 f" Owner reported {group['count']} {label}.")
                lines.append("   Posting identities unverified.")
                continue
            decision = ("one repeated posting" if source["choice"] == "single"
                        else "two separate charges combined at source")
            lines += [f"   Owner reported {decision}.",
                      f"   Prior {source['format']} rows {source['first']} and {source['second']}"
                      f" → current row {source['row']}. Posting identities unverified."]
    comparing = len(revisions) == 2
    lines += ["", f"Net change   {unit} {review['change']}" if comparing
              else "One period cannot show a change.", "",
              "Provider numbers follow the on-screen order. Aliases are omitted."]
    for number, driver in enumerate(review["drivers"], 1):
        amounts = (f"{driver['before']} → {driver['after']}  ({driver['change']})"
                   if comparing else driver["after"])
        lines.append(f"Provider {number}   {amounts}")
        for i, revision in enumerate(revisions, 1):
            rows = [str(row["number"]) for row in revision.data["rows"]
                    if row["provider"] == driver["provider"]]
            if rows:
                lines.append(f"   Export {i} · source rows {', '.join(rows)}")

    lines.extend(["", "Check usage and unit rates against the cited rows before acting.",
                  "Scope confirmed by the uploader. Completeness and payment status are unknown.",
                  "A change in charges alone cannot establish cause or realized savings.",
                  "Review dates and amounts before sharing."])
    return "\n".join(lines) + "\n"
