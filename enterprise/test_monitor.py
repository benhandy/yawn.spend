"""Exercise the authenticated HTTP contract using two independent workspaces."""

from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from .models import Membership
from .test_ops import Rehearsal
from .watch_input import sample_policy, sample_rows


class BudgetJourney(Rehearsal):
    def setUp(self):
        super().setUp()
        self.owner_seat = self.owner("East")
        self.east = self.signed_in(self.owner_seat)
        self.west = self.signed_in(self.owner("West"))
        self.reviewer = Membership.objects.create(workspace=self.owner_seat.workspace,
            user=User.objects.create_user("Reviewer"), role="reviewer", can_export=False)
        self.reader = self.signed_in(self.reviewer)

    def current(self, client=None):
        return (client or self.east).get("/budget/").context

    def submit_budget(self, action, client=None, **values):
        client = client or self.east
        data = {"token": self.current(client)["token"], "action": action, **values}
        return client.post("/budget/", data)

    def test_schedule_access_replacement_removal_and_revision(self):
        from datetime import timedelta
        from urllib.parse import urlencode
        self.assertEqual(self.submit_budget("example").status_code, 302)
        old = self.current()
        data = dict(day=str(timezone.now().date() + timedelta(days=3)), type="Workload",
                    label="April training", plan_confirm="yes", amount="20000")
        self.assertEqual(self.submit_budget("plan", **data).status_code, 302)
        self.assertContains(self.reader.get("/budget/"), "$227,500")
        self.assertNotContains(self.reader.get("/budget/"), "Save minimum")
        self.assertNotContains(self.west.get("/budget/"), "April training")
        self.assertContains(self.submit_budget("export"), "April training")
        self.assertEqual(self.submit_budget("export", token=old["token"]).status_code, 409)
        for action in ("plan", "unplan"):
            body = urlencode(dict(data, action=action, token=self.current(self.reader)["token"]))
            self.assertEqual(self.reader.post("/budget/", body,
                             content_type="application/x-www-form-urlencoded").status_code, 403)
        self.assertEqual(self.submit_budget("plan", **data).status_code, 422)
        self.assertEqual(self.submit_budget("plan", **dict(data, amount="0", replace="yes")).status_code, 422)
        self.assertEqual(self.current()["result"]["plan_lift"], "$12,000")
        self.assertEqual(self.submit_budget("plan", **dict(data, amount="25000", replace="yes")).status_code, 302)
        self.assertEqual(self.current()["result"]["outlook"], "$232,500")
        self.assertEqual(self.submit_budget("unplan", day=data["day"]).status_code, 422)
        self.assertEqual(self.submit_budget("unplan", **data).status_code, 302)
        self.assertEqual(self.current()["result"]["outlook"], "$215,500")

    def test_notice_outbox_and_version_bound_brief(self):
        self.assertEqual(self.submit_budget("example").status_code, 302)
        old = self.current()
        self.assertContains(self.east.get("/"), "$35,500")
        self.assertContains(self.east.get("/"), "cycle ends <time>" + old["policy"]["end"])
        self.assertNotContains(self.west.get("/budget/"), "$35,500")
        page = self.reader.get("/budget/")
        self.assertContains(page, "$35,500")
        self.assertContains(page, "Review start ·")
        self.assertContains(page, "Outlook and recent pace are the same projection")
        self.assertContains(page, "Average absolute miss · $1,714.29 over 7 next-day checks")
        self.assertNotContains(self.west.get("/budget/"), "Average absolute miss")
        self.assertNotContains(page, "at the latest")
        self.assertLess(page.content.index(b"Recorded<strong>$87,500"),
                        page.content.index(b"Estimated close<strong>$215,500"))
        self.assertNotContains(self.reader.get("/budget/"), "Local outbox")
        for action in ["ack", "archive", "note", "pause", "export", "run"]:
            self.assertEqual(self.submit_budget(action, self.reader).status_code, 403)
        self.assertEqual(self.submit_budget("example", self.west, token=old["token"]).status_code, 409)
        self.assertContains(self.submit_budget("compare", target="5000"), "$188,500")
        with patch("enterprise.monitor.health", return_value="Check missed"):
            held = self.east.get("/budget/")
            self.assertContains(held, "Remaining at ")
            self.assertNotContains(held, "Estimated close<strong>")
            self.assertNotContains(held, 'href="#calculation">Estimated close')
            for guidance in ("Waiting seven days at", "Average absolute miss", "Stay at or below", "Review start ·"):
                self.assertNotContains(held, guidance)
            self.assertEqual(self.submit_budget("compare", target="5000").status_code, 422)
            self.assertEqual(self.submit_budget("export").status_code, 422)
        self.assertEqual(self.submit_budget("ack").status_code, 302)
        self.assertEqual(self.submit_budget("export", token=old["token"]).status_code, 409)
        self.assertEqual(self.submit_budget("note", note="Check rates on Friday").status_code, 302)
        report = self.submit_budget("export")
        self.assertContains(report, "Check rates on Friday")
        self.assertContains(report, "Spreadsheet · $87,500 ÷ 14 complete days × 30 cycle days = $187,500")
        self.assertContains(self.reader.get("/budget/"), "$28,000 above straight-line pace")
        self.assertNotContains(self.west.get("/budget/"), "Compare spreadsheet pace")
        self.assertContains(report, "Average absolute miss · $1,714.29 over 7 next-day checks")
        self.assertContains(report, " · absolute miss ", count=7)
        self.assertContains(report, "$215,500")
        self.assertContains(report, "$35,500")
        self.assertEqual(self.submit_budget("archive", confirm="yes").status_code, 302)
        self.assertFalse(self.current()["policy"])
        self.assertEqual(self.submit_budget("example").status_code, 302)
        self.assertNotContains(self.submit_budget("export"), "Check rates on Friday")
        self.reviewer.delete()
        self.assertEqual(self.reader.get("/budget/").status_code, 403)

    def test_notes_retain_stage_and_due_date_until_cleared(self):
        from datetime import timedelta
        self.submit_budget("example")
        now = timezone.now()
        today = str(now.date())
        self.assertEqual(self.submit_budget("note", note="Rate check", decision="plan",
                                            followup=today).status_code, 302)
        page = self.east.get("/budget/")
        self.assertContains(page, 'value="plan" selected')
        self.assertContains(page, f'name="followup" value="{today}"')
        with patch("enterprise.watch.timezone") as clock:
            clock.now.return_value = now + timedelta(days=1)
            self.assertEqual(self.submit_budget("note", note="Asked finance", followup=today).status_code, 302)
            self.assertEqual(self.submit_budget("note", note="Pending").status_code, 302)
            self.assertEqual(self.current()["state"]["decision"], "plan")
            self.assertContains(self.east.get("/"), "Budget follow-up due")
            self.assertEqual(self.submit_budget("note", note="New date", followup=str(
                now.date() - timedelta(days=1))).status_code, 422)
            self.assertEqual(self.submit_budget("note", note="Done", followup="").status_code, 302)
            self.assertFalse(self.current()["state"]["followup"])

    def test_return_is_read_only_and_shared_decision_is_version_bound(self):
        self.submit_budget("example")
        today = str(timezone.now().date())
        self.assertContains(self.east.get("/budget/"), "No decision recorded this cycle.")
        self.assertEqual(self.submit_budget("note", note="Review reservation", followup=today).status_code, 302)
        checkpoint = self.current()
        version = checkpoint["state"]["version"]
        for client in (self.east, self.reader, self.signed_in(self.owner_seat)):
            page = client.get("/budget/")
            self.assertContains(page, "Follow-up due · " + today)
            self.assertContains(page, "Review reservation")
            self.assertEqual(page.context["since"]["version"], version)
            self.assertEqual(page.context["state"]["version"], version)
            self.assertFalse(page.context["state"]["acknowledged"])
        self.assertEqual(self.submit_budget("note", self.reader, note="Unauthorized").status_code, 403)
        self.assertEqual(self.submit_budget("ack").status_code, 302)
        self.assertEqual(self.submit_budget("note", token=checkpoint["token"], note="Stale").status_code, 409)
        self.assertContains(self.reader.get("/budget/"), "Acknowledged · risk still open")
        self.assertNotContains(self.west.get("/budget/"), "Review reservation")
        self.assertEqual(self.submit_budget("pause").status_code, 302)
        self.assertIsNone(self.current().get("since"))
        self.assertEqual(self.submit_budget("resume").status_code, 302)
        self.assertIsNone(self.current().get("since"))
        self.assertContains(self.reader.get("/budget/"), "Follow-up due · " + today)

    def test_followup_survives_history_window(self):
        self.submit_budget("example")
        today = str(timezone.now().date())
        self.assertEqual(self.submit_budget("note", note="Review unit rates", followup=today).status_code, 302)
        self.assertContains(self.east.get("/"), "Budget follow-up due")
        self.assertEqual(self.submit_budget("note", note="Review", followup="yesterday").status_code, 422)
        from .watch_report import brief
        state = self.current()["state"]
        report = brief(state | {"history": []})
        self.assertIn("Current decision · Review unit rates", report)
        self.assertIn("Next review · " + today, report)
        self.assertIn("First projection · $215,500", report)

    def test_diverging_estimates_on_every_review_surface(self):
        from datetime import timedelta
        today = timezone.now().date()
        policy = sample_policy(today + timedelta(days=4))
        self.assertEqual(self.submit_budget("save", **policy, agree="on").status_code, 302)
        lines = ["date,scope,unit,amount"] + [
            f"{day},Northstar / production,USD,{value}" for day, value in sample_rows(policy, today)]
        file = SimpleUploadedFile("days.csv", "\n".join(lines).encode())
        self.assertEqual(self.submit_budget("import", daily=file, complete="yes").status_code, 302)
        state = self.current()["state"]
        self.assertEqual(state["result"]["status"], "projected")
        # A new level without an imminent crossing stays visible on Watch.
        self.assertEqual(state["priority"], "Watch")
        self.assertFalse(state["notice"])
        self.assertContains(self.east.get("/budget/"), "Why watch?")
        self.assertContains(self.east.get("/budget/"), "No new notice")
        self.assertNotContains(self.reader.get("/budget/"), "No new notice")
        self.assertNotContains(self.west.get("/budget/"), "Why watch?")
        for text in ("Forecasts disagree.", "$35,500 over", "$4,500 left"):
            self.assertContains(self.east.get("/"), text)
            self.assertContains(self.reader.get("/budget/"), text)
            self.assertContains(self.submit_budget("export"), text)
            self.assertNotContains(self.west.get("/budget/"), text)
        self.assertNotContains(self.reader.get("/budget/"), "Local outbox")
        with patch("enterprise.monitor.health", return_value="Check missed"):
            self.assertNotContains(self.reader.get("/budget/"), "Forecasts disagree.")
            self.assertNotContains(self.east.get("/budget/"), "Why watch?")
            self.assertEqual(self.submit_budget("export").status_code, 422)

    def test_daily_replacement_and_preservation(self):
        today = timezone.now().date()
        policy = sample_policy(today)
        self.assertEqual(self.submit_budget("save", **policy, agree="on").status_code, 302)
        rows = sample_rows(policy, today)
        def send(entries, **values):
            lines = ["date,scope,unit,amount"] + [f"{d},Northstar / production,USD,{v}" for d, v in entries]
            file = SimpleUploadedFile("days.csv", "\n".join(lines).encode())
            return self.submit_budget("import", daily=file, complete="yes", **values)
        self.assertEqual(send(rows).status_code, 302)
        before = self.current()["state"]["version"]
        self.assertEqual(send(rows).status_code, 302)
        self.assertEqual(send(rows[:-1]).status_code, 422)
        self.assertEqual(send(rows + [[str(today), "10"]]).status_code, 422)
        self.assertEqual(send(rows + [rows[-1]]).status_code, 422)
        rows[-1][1] = "1"
        self.assertEqual(send(rows).status_code, 422)
        self.assertEqual(self.current()["state"]["version"], before)
        self.assertEqual(self.submit_budget("note", decision="plan", note="Check price").status_code, 302)
        self.assertContains(self.reader.get("/"), "Planned action · Check price")
        self.assertContains(self.reader.get("/budget/"), "No daily totals changed.")
        self.assertEqual(send(rows, corrected="yes").status_code, 302)
        for client in (self.reader, self.east):
            review = client.get("/budget/")
            checkpoint = review.content.decode().split('class="checkpoint"', 1)[1].split('href="#comparison"', 1)[0]
            self.assertIn("1 revised day · 0 new days", checkpoint)
            comparison = review.context["since"]["outlook"]
            self.assertTrue(comparison)
            self.assertIn(comparison, checkpoint)
        for report in [self.reader.get("/budget/"), self.submit_budget("export")]:
            self.assertContains(report, "Revised days · 1. New days · 0. Recorded · $87,500 → $79,501.")
        with patch("enterprise.monitor.health", return_value="Check missed"):
            held = self.east.get("/budget/")
            self.assertContains(held, "Remaining at ")
            self.assertNotContains(held, "Estimated close<strong>")
            self.assertNotContains(held, 'href="#calculation">Estimated close')
            for guidance in ("Waiting seven days at", "Average absolute miss", "Stay at or below", "Review start ·"):
                self.assertNotContains(held, guidance)
            self.assertNotContains(self.reader.get("/budget/"), "Since <a")
        self.assertNotContains(self.west.get("/"), "Check price")
        self.assertNotEqual(self.current()["state"]["version"], before)
        self.assertContains(self.reader.get("/budget/"), "Latest correction · 1 revised day")
        self.assertNotContains(self.west.get("/budget/"), "Latest correction")
        self.assertContains(self.submit_budget("export"), "8000 → 1")
        self.assertEqual(self.submit_budget("pause").status_code, 302)
        self.assertEqual(send(rows).status_code, 422)
        self.assertEqual(self.submit_budget("resume").status_code, 302)

    def test_scoped_warning_and_source_tokens(self):
        policy = sample_policy(timezone.now().date())
        self.assertEqual(self.submit_budget("save", **policy, agree="on").status_code, 302)
        old = self.current()["token"]
        self.assertEqual(self.submit_budget("source-connect", kind="csv", complete="yes").status_code, 302)
        self.assertEqual(self.submit_budget("source-disconnect", token=old).status_code, 409)
        self.assertEqual(self.submit_budget("source-disconnect", self.reader).status_code, 403)
        self.assertEqual(self.submit_budget("export").status_code, 422)
        self.assertContains(self.east.get("/"), "Northstar / production")
        self.assertContains(self.east.get("/"), policy["end"])
        self.assertNotContains(self.west.get("/"), "Northstar / production")
        self.assertNotContains(self.reader.get("/budget/"), self.current()["source"]["path"])
        self.assertEqual(self.submit_budget("source-disconnect").status_code, 302)

    def test_investigation_does_not_resolve_exposure(self):
        self.submit_budget("example")
        initial = self.current()["state"]
        self.assertTrue(initial["actionable"])
        for stage in ("investigate", "plan", "reported", "reviewed"):
            self.assertEqual(self.submit_budget("note", note="Review usage", decision=stage).status_code, 302)
            state = self.current()["state"]
            self.assertEqual(state["result"], initial["result"])
            self.assertEqual(state["decision"], stage)
            self.assertTrue(state["active"])
            self.assertFalse(state["notice"])
        self.assertEqual(self.submit_budget("note", note="Review", decision="verified").status_code, 422)
        report = self.submit_budget("export")
        self.assertContains(report, "Owner-reported action")
        self.assertContains(report, "Provider publication time · unknown")
        self.assertContains(report, "Outcome reviewed")
        self.assertNotContains(self.west.get("/budget/"), "Review usage")

    def test_response_time_is_versioned_with_the_review(self):
        self.submit_budget("example")
        old = self.current()
        self.assertEqual(old["response"]["lead_days"], 3)
        data = dict(old["policy"], agree="on", lead_days="7")
        self.assertEqual(self.submit_budget("save", self.reader, **data).status_code, 403)
        self.assertEqual(self.submit_budget("save", **(data | {"lead_days": "15"})).status_code, 422)
        self.assertEqual(self.submit_budget("save", **data).status_code, 302)
        plan = self.current(self.reader)["response"]
        self.assertEqual(plan["lead_days"], 7)
        self.assertTrue(plan["deadline"])
        self.assertContains(self.submit_budget("export"), "Review start · " + plan["deadline"])
        self.assertEqual(self.submit_budget("export", token=old["token"]).status_code, 409)
        self.assertFalse(self.current(self.west)["policy"])
        self.assertEqual(self.submit_budget("save", **(data | {"lead_days": "0"})).status_code, 302)
        self.assertEqual(self.current()["response"]["lead_days"], 0)

    def test_scheduled_exception_links_and_freshness_gate(self):
        from pathlib import Path
        today = timezone.now().date()
        policy = sample_policy(today)
        self.submit_budget("save", **policy, agree="on")
        self.submit_budget("source-connect", kind="csv", automatic="yes", complete="yes")
        path = Path(self.current()["source"]["path"])
        rows = sample_rows(policy, today)

        def deliver(entries):
            tmp = path.with_suffix(".tmp")
            tmp.write_text("date,scope,unit,amount\n" + "".join(
                f"{day},Northstar / production,USD,{v}\n" for day, v in entries))
            tmp.replace(path)
            self.assertEqual(self.submit_budget("source-refresh").status_code, 302)

        deliver(rows[:2])
        self.assertContains(self.east.get("/"), "Check delivery")
        self.assertTrue(self.current()["feed"]["lag"])
        self.assertEqual(self.submit_budget("export").status_code, 422)
        self.assertEqual(self.submit_budget("pause").status_code, 302)
        self.assertEqual(self.submit_budget("export").status_code, 422)
        self.assertEqual(self.submit_budget("resume").status_code, 302)
        self.assertEqual(self.submit_budget("export").status_code, 422)
        deliver(rows)
        self.assertFalse(self.current()["feed"]["exception"])
        self.assertContains(self.east.get("/"), "$35,500")
        rows[-1][1] = "7000"
        deliver(rows)
        self.assertContains(self.east.get("/"), '/budget/#source-review')
        self.assertContains(self.east.get("/budget/"), "1 revised day · 0 new days")
        self.assertNotContains(self.reader.get("/"), '/budget/#source-review')
        self.assertNotContains(self.reader.get("/budget/"), "Proposed")
        self.assertNotContains(self.west.get("/"), "Correction awaiting review")
        self.assertEqual(self.submit_budget("export").status_code, 422)
        self.assertEqual(self.submit_budget("source-accept", corrected="yes").status_code, 302)
        self.assertFalse(self.current()["feed"]["exception"])
        self.assertContains(self.submit_budget("export"), "$86,500")

    def test_issued_close_in_review_and_bound_brief(self):
        from datetime import datetime, timezone as utc
        from . import watch

        def change(action, day, **payload):
            state = watch.read(self.owner_seat)
            now = datetime.fromisoformat(day).replace(tzinfo=utc.utc)
            return watch.change(self.owner_seat, state["version"], action, payload, now=now)

        change("save", "2024-04-08", scope="Synthetic", start="2024-04-01", end="2024-04-30",
               interval=60, freshness=0, threshold=95, limit="300", kind="USD", rate="", synthetic=False)

        def april(values):
            return [[f"2024-04-{i:02d}", str(v)] for i, v in enumerate(values, 1)]

        change("import", "2024-04-08", rows=april([12]*7))
        first = change("import", "2024-05-01", rows=april([12]*7 + [9]*23))
        token = self.current()["token"]
        latest = change("import", "2024-05-05", rows=april([12]*7 + [9]*20 + [25, 9, 9]), corrected=True)
        self.assertEqual(self.submit_budget("export", token=token).status_code, 409)
        def download(client):
            from urllib.parse import urlencode
            data = urlencode(dict(token=self.current(client)["token"], action="export"))
            return client.post("/budget/", data, content_type="application/x-www-form-urlencoded")

        self.assertEqual(download(self.reader).status_code, 403)
        self.reviewer.can_export = True
        self.reviewer.save(update_fields=["can_export"])
        for client in (self.east, self.reader):
            for response in (client.get("/budget/"), download(client)):
                for phrase in ("First forecast · outlook $360", "First close · $291", "Revised close · $307",
                               "First outlook error · $69 → $53", f"Revision {first['version']}",
                               f"Revision {latest['version']}"):
                    self.assertContains(response, phrase)
                for private in ("First local projection notice", "First projected risk", "22 UTC calendar days earlier"):
                    if client is self.east:
                        self.assertContains(response, private)
                    else:
                        self.assertNotContains(response, private)
        self.assertNotContains(self.west.get("/budget/"), "Forecasts as issued")

    def test_owner_schedules_optional_read_and_can_remove_it(self):
        terms = dict(scope="Monthly", start="2028-01-01", end="2028-01-31",
                     kind="USD", limit="120", threshold=95, freshness=0, interval=1440,
                     agree="on", export_time="06:30")
        for bad in (dict(export_time="6:30"), dict(interval=60), dict(catch_up="on")):
            self.assertEqual(self.submit_budget("save", **(terms | bad)).status_code, 422)
        self.assertFalse(self.current()["policy"])
        self.assertEqual(self.submit_budget("save", **terms).status_code, 302)
        self.assertEqual(self.current()["policy"]["export_time"], "06:30")
        self.assertNotContains(self.reader.get("/budget/"), "id_export_time")
        self.assertEqual(self.submit_budget("save", self.reader, **terms).status_code, 403)
        self.assertEqual(self.submit_budget("save", **(terms | dict(export_time=""))).status_code, 302)
        self.assertNotIn("regular_read", self.current()["policy"])

    def test_workload_review_is_separate_from_warnings_and_cannot_cross_workspaces(self):
        from urllib.parse import urlencode
        today = timezone.now().date()
        self.assertEqual(self.submit_budget("example").status_code, 302)
        before = self.current()["state"]
        payload = dict(reference="Training batch", day=before["rows"][-1][0], amount="3500",
                       confirm="yes", status="finished")
        for name in ("workload", "withdraw"):
            body = urlencode(dict(payload, action=name, token=self.current(self.reader)["token"]))
            self.assertEqual(self.reader.post("/budget/", body,
                             content_type="application/x-www-form-urlencoded").status_code, 403)
        self.assertEqual(self.submit_budget("workload", **(payload | dict(amount="9001"))).status_code, 422)
        token = self.current()["token"]
        self.assertEqual(self.submit_budget("workload", **payload).status_code, 302)
        after = self.current()["state"]
        self.assertEqual(after["work"]["revision"], before["version"])
        self.assertEqual(after["what_if"]["exact"], "207500")
        self.assertFalse(after["notice"])
        for key in ("policy", "result", "checked", "due", "original", "rows", "acknowledged",
                    "outlook_mark", "pace_mark", "active", "review_open", "urgent_seen", "issued"):
            self.assertEqual(before[key], after[key], key)
        self.assertContains(self.reader.get("/budget/"), "Training batch")
        self.assertNotContains(self.reader.get("/budget/"), "Remove assumption")
        self.assertNotContains(self.west.get("/budget/"), "Training batch")
        self.assertContains(self.submit_budget("export"), "Conditional close · $207,500")
        self.assertEqual(self.submit_budget("workload", token=token, **payload).status_code, 409)
        payload.update(status="recurring", next=str(today))
        self.assertEqual(self.submit_budget("workload", **payload).status_code, 422)
        self.assertEqual(self.submit_budget("workload", replace="yes", **payload).status_code, 302)
        self.assertEqual(self.current()["state"]["what_if"]["exact"], "211000")
        self.assertEqual(self.submit_budget("withdraw", confirm="yes").status_code, 302)
        self.assertNotIn("work", self.current()["state"])
        self.assertNotIn("what_if", self.current()["state"])
