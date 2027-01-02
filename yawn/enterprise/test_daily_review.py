"""End-to-end workspace checks with a second, unrelated membership."""
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from . import watch
from .models import BudgetEvent, BudgetWatch, CostReview, Membership
from .test_ops import Rehearsal


class Overview(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("Studio")
        self.client = self.signed_in(self.seat)
        reader = Membership.objects.create(workspace=self.seat.workspace,
            user=User.objects.create_user("Reader"), role="reviewer", can_export=False)
        self.reader = self.signed_in(reader)
        self.other = self.signed_in(self.owner("Other"))
        self.today = timezone.now().date()
        self.start = self.today - timedelta(days=14)
        self.form = dict(token=self.client.get("/").context["start_ticket"], action="start-daily",
                         scope="Studio / testing", start=str(self.start), end=str(self.today + timedelta(days=15)),
                         kind="USD", limit="180000", interval=60, threshold=90, freshness=0, lead_days=3,
                         agree="on", complete="yes")

    def submit(self, client=None, count=14, **changes):
        lines = ["date,scope,unit,amount"] + [
            f"{self.start+timedelta(days=i)},Studio / testing,USD,{4500 if i<7 else 8000}"
            for i in range(count)]
        file = SimpleUploadedFile("daily.csv", "\n".join(lines).encode())
        return (client or self.client).post("/budget/", self.form | dict(daily=file) | changes)

    def test_projected_variance_identifies_the_end_of_the_cycle(self):
        self.assertEqual(self.submit().status_code, 302)
        for route in ("/", "/budget/"):
            page = self.client.get(route)
            self.assertContains(page, (self.today + timedelta(days=15)).strftime("Projected by %-d %b"))
            self.assertNotContains(page, "Last 7 days</span><strong>")

    def test_old_confirmation_cannot_clear_a_new_budget_without_a_saved_bill(self):
        from . import retention
        retention.initialize()
        before = self.client.get("/delete/").context["token"]
        self.assertEqual(self.submit().status_code, 302)
        response = self.client.post("/delete/", {"token": before, "confirm": "yes"})
        self.assertContains(response, "Review the data again", status_code=409)
        self.assertEqual(len(watch.read(self.seat)["rows"]), 14)
        self.assertContains(self.client.get("/delete/"), "14 accepted days in this cycle")

    def test_initial_import_is_atomic_and_not_a_bill(self):
        for options in [dict(complete=""), dict(agree=""), dict(scope="Wrong"),
                        dict(kind="credits"), dict(count=15), dict(end=str(self.start))]:
            response = self.submit(**options)
            self.assertContains(response, "Nothing saved", status_code=422)
            self.assertFalse(BudgetWatch.objects.exists())
            self.assertFalse(BudgetEvent.objects.exists())
        with patch("enterprise.monitor.ops.paused", return_value=True):
            self.assertEqual(self.submit().status_code, 422)
        self.assertRedirects(self.submit(), "/")
        self.assertEqual(self.submit().status_code, 409)
        self.assertFalse(CostReview.objects.exists())
        page = self.client.get("/")
        self.assertFalse(page.context["history"])
        state = watch.read(self.seat)
        self.assertRegex(state["file_digest"], "^[0-9a-f]{64}$")
        self.assertContains(self.client.get("/budget/"), state["file_digest"])
        self.assertNotIn("provenance", state)
        self.assertEqual(page.context["day"]["decision"]["selected"], "$35,500 over")
        for value in ("$87,500", "$92,500", "$215,500", "$5,781.25"):
            self.assertContains(page, value)
        self.assertNotContains(page, 'id="route-daily"')

    def test_references_use_the_same_snapshot_and_the_projected_excess_is_labelled(self):
        self.assertEqual(self.submit().status_code, 302)
        for client in (self.client, self.reader):
            page = client.get("/")
            snapshot = page.context["day"]
            self.assertEqual(snapshot["recorded"], "$87,500")
            self.assertContains(page, "Forecast for ")
            self.assertContains(page, "Projected over budget.")
            self.assertContains(page, "Estimated close <span>[3]</span>")
            self.assertContains(page, "14 accepted UTC days")
            self.assertContains(page, "14 complete UTC days")
            self.assertContains(page, 'id="outlook-proof"', count=1)
            self.assertContains(page, f"revision {snapshot['version']}.")
        self.assertNotContains(self.other.get("/"), "14 accepted UTC days")

    def test_owner_isolation_and_read_only_scenarios(self):
        self.assertEqual(self.submit(self.reader).status_code, 403)
        self.assertEqual(self.submit(self.other).status_code, 409)
        self.assertEqual(self.submit().status_code, 302)
        self.assertNotContains(self.other.get("/"), "Studio / testing")
        page = self.reader.get("/")
        self.assertNotContains(page, 'id="route-month"')
        scenario = dict(token=page.context["scenario_token"], target="5000", action="compare")
        before = BudgetEvent.objects.count()
        self.assertEqual(self.reader.post("/budget/", scenario).status_code, 403)  # no multipart access

        def compare(client):
            return client.post("/budget/", urlencode(scenario), content_type="application/x-www-form-urlencoded")

        response = compare(self.reader)
        self.assertContains(response, "$167,500")
        self.assertContains(response, "$188,500")
        self.assertContains(response, "$8,000 a day")
        for offset in (0, 7):
            day = self.today + timedelta(days=offset)
            self.assertContains(response, f"{day.day} {day:%b %Y} UTC")
        self.assertNotContains(response, "($0 over)")
        self.assertEqual(BudgetEvent.objects.count(), before)
        self.assertEqual(compare(self.other).status_code, 409)
        watch.change(self.seat, page.context["day"]["version"], "note",
                     dict(note="Review the rate", followup=str(self.today), decision="plan"))
        self.assertEqual(compare(self.reader).status_code, 409)
        self.assertContains(self.reader.get("/"), "View follow-up")
        self.assertContains(self.client.get("/"), "Update follow-up")
        self.assertNotContains(self.reader.get("/"), "Update follow-up")

    def test_stale_and_missing_days_never_get_a_current_outlook(self):
        self.assertEqual(self.submit(count=10, limit="20000").status_code, 302)
        home = self.client.get("/")
        self.assertNotContains(home, "Estimated close")
        self.assertContains(home, "Already $35,500 over")
        self.assertFalse(home.context["day"]["can_try"])
        self.assertContains(home, "Evidence overdue")

    def test_budget_note_does_not_become_a_login_baseline(self):
        self.assertEqual(self.submit().status_code, 302)
        one = self.client.get("/").context["day"]
        self.assertIsNone(one["since"])
        two = watch.change(self.seat, one["version"], "note",
                           dict(note="Check charges", decision="investigate", followup=""))
        rows = [list(x) for x in two["rows"]]
        rows[0][1] = "4530"
        watch.change(self.seat, two["version"], "import", dict(rows=rows, corrected=True))
        for client in [self.reader, self.client, self.client]:
            home = client.get("/")
            self.assertContains(home, "Revised days · 1")
            self.assertContains(home, "$87,500 → $87,530")
            self.assertContains(home, "/budget/#comparison")

    def test_penny_change_without_a_note_reaches_both_roles_and_export(self):
        self.assertEqual(self.submit(limit="240000").status_code, 302)
        state = watch.read(self.seat)
        for price in ("4123.08", "4123.07"):
            rows = [r[:] for r in state["rows"]]
            rows[0][1] = price
            state = watch.change(self.seat, state["version"], "import", dict(rows=rows, corrected=True))
        self.assertEqual(state["priority"], "Review now")
        self.assertIn("Forecasts disagree", state["notice"])
        for client in (self.client, self.reader):
            self.assertContains(client.get("/"), "Forecast change +$49,107.77")
            page = client.get("/budget/")
            for label in ("+$49,107.77", "−$0.01", "+$49,107.78", "$215,123.07", "$264,230.85"):
                self.assertContains(page, label)
        token = self.client.get("/budget/").context["token"]
        brief = self.client.post("/budget/", dict(action="export", token=token))
        self.assertContains(brief, "Total forecast change · +$49,107.77")
        self.assertContains(brief, "Change of method vs recent pace · +$49,107.78")
        self.assertNotContains(self.other.get("/budget/"), "49,107.77")
        watch.change(self.seat, state["version"], "pause", {})
        self.assertNotContains(self.client.get("/budget/"), 'id="forecast-movement"')
        self.assertEqual(self.client.post("/budget/", dict(action="export", token=token)).status_code, 409)

    def test_cloud_picker_only_authorizes_preview(self):
        export = Path(__file__).resolve().parents[1]/"evaluation/full96/example/azure-full.csv"
        def post(client, action):
            return client.post("/budget/full/", dict(token=token, action=action, confirm="yes",
                               source=SimpleUploadedFile("cost.csv", export.read_bytes())))
        token = self.client.get("/").context["month_ticket"]
        self.assertEqual(post(self.reader, "preview").status_code, 403)
        self.assertEqual(post(self.other, "preview").status_code, 409)
        self.assertEqual(post(self.client, "save").status_code, 409)
        self.assertTrue(post(self.client, "preview").context["preview"])
        self.assertFalse(CostReview.objects.exists())

    def test_earlier_crossing_estimate_cannot_become_an_observed_excess(self):
        self.assertEqual(self.submit(limit="87500").status_code, 302)
        day = self.client.get("/").context["day"]
        self.assertTrue(day["result"]["crossing"])
        with patch("enterprise.monitor.health", return_value="Scheduled check overdue."):
            home = self.client.get("/")
            self.assertNotContains(home, "Already $0 over")
            self.assertContains(home, "Budget exhausted")
            self.assertNotContains(home, "Estimated close")
        watch.change(self.seat, day["version"], "pause", {})
        self.assertContains(self.client.get("/"), "Budget exhausted")

    def test_paused_check_still_reports_settled_excess(self):
        self.assertEqual(self.submit(limit="87000").status_code, 302)
        day = self.client.get("/").context["day"]
        watch.change(self.seat, day["version"], "pause", {})
        page = self.client.get("/")
        self.assertContains(page, "Already $500 over")
        self.assertContains(page, "Monitoring paused")
        self.assertNotContains(page, 'id="day-target"')
