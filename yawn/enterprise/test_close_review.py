"""Use accepted Spending revisions, actual budget events and PostgreSQL role checks."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connections

from pilot import finance, store
from . import close_math, watch
from .models import Membership
from .test_ops import Rehearsal

URL = "/budget/close/"
POLICY = dict(scope="Cedar / compute", kind="USD", start="2025-04-01", end="2025-04-04",
              paused=False, synthetic=False, interval=60, freshness=0, limit="180000", threshold=90, rate="")
ROWS = [[f"2025-04-0{i}", "45000"] for i in range(1, 5)]


def bill(last="47400", total="182400"):
    lines = "".join(f"{day},Pine,{last if i == 3 else value},USD\n" for i, (day, value) in enumerate(ROWS))
    raw = f"date,provider,amount,currency\n{lines},Total,{total},USD\n"
    return finance.parse(raw.encode(), "csv")


def proof(kind, last=None):
    source, provider = ("M", "ALL") if kind == "usage" else ("S", "Pine")
    return close_math.HEADER + "\n" + "".join(
        f"{kind},{source}123,Cedar,compute,2025-04-01,2025-04-04,USD,service,{day},{provider},"
        f"{source}{i},{last if last and i == 3 else value}\n" for i, (day, value) in enumerate(ROWS))


class Close(Rehearsal):
    def setUp(self):
        super().setUp()
        self.a, self.b = self.owner("East"), self.owner("West")
        self.client = self.signed_in(self.a)
        self.reader = Membership.objects.create(workspace=self.a.workspace, role="reviewer", can_export=False,
                                                user=User.objects.create_user("Reader"))
        self.read = self.signed_in(self.reader)
        self.now = datetime(2025, 4, 4, 12, tzinfo=timezone.utc)
        self.change("save", POLICY)
        self.change("import", dict(rows=ROWS[:3]))
        self.now = self.now.replace(day=5)
        self.change("import", dict(rows=ROWS))
        self.revision = store.save(self.a, 0, bill())
        self.payload = dict(bill=self.revision.pk, action="bind", confirm="yes",
                            usage=proof("usage"), statement=proof("statement", "47400"))

    def change(self, action, data):
        return watch.change(self.a, watch.read(self.a)["version"], action, data, now=self.now)

    def token(self, client=None):
        return (client or self.client).get(URL).context["token"]

    def bind(self, **kw):
        return self.client.post(URL, dict(token=self.token()) | self.payload | kw)

    def test_day_citations_are_scope_bound_and_withdrawn_after_revision(self):
        self.assertEqual(self.bind().status_code, 302)
        for client in (self.client, self.read):
            screen = client.get("/")
            citation = screen.context["settlement"]["url"]
            self.assertContains(screen, citation + "#bill-lines")
            self.assertEqual(client.get(citation).status_code, 200)
            self.assertEqual(client.get(citation + "&evidence=stale").status_code, 409)
            self.assertEqual(screen.context["settlement"], {"url": citation,
                "label": "USD +2,400 unexplained", "billed": "182,400",
                "recorded": "180,000", "count": 1, "day": "2025-04-04"})
            page = client.get(URL)
            self.assertContains(page, "<small>Usage row 5 · Statement rows 5</small></summary>", count=1)
            for phrase in ("Recorded 45,000 · billed 47,400", "All providers · M123 · M3 · USD 45000",
                           "These rows cannot tell us which provider accounts for the difference.",
                           "S123 · Row 5 · S3 · Pine · USD 47400", 'id="bill-lines"', 'id="usage-lines"'):
                self.assertContains(page, phrase)
        report = self.client.post(URL, dict(action="export", token=self.token()))
        self.assertContains(report, "Recorded USD 45000 · billed USD 47400")
        self.assertContains(report, "Usage combines all providers.")
        self.change("import", dict(rows=ROWS[:3]+[[ROWS[-1][0], "47400"]], corrected=True))
        self.assertEqual(self.read.get("/").context["settlement"], {"label": "Recheck the bill"})
        self.assertNotContains(self.read.get(URL), "S123 · Row 5")
        self.assertNotContains(self.read.get(citation), "S123", status_code=409)
        self.assertNotContains(self.signed_in(self.b).get(citation), "M123", status_code=409)

    def test_return_exposes_only_the_live_single_day_pair(self):
        self.assertEqual(self.bind().status_code, 302)
        for client in (self.client, self.read):
            page = client.get("/")
            for text in ("Recorded 45,000 · billed 47,400", "M123 · M3 · USD 45000",
                         "S123 · Row 5 · S3 · Pine · USD 47400", "Usage combines all providers."):
                self.assertContains(page, text)
            self.assertContains(page, page.context["settlement"]["url"] + "#close-result")
        self.assertNotContains(self.signed_in(self.b).get("/"), "M123")
        self.change("import", dict(rows=ROWS[:3]+[[ROWS[-1][0], "47400"]], corrected=True))
        for client in (self.client, self.read):
            page = client.get("/")
            self.assertContains(page, "Recheck the bill")
            self.assertNotContains(page, "M123")
            self.assertNotContains(page, "S123")

    def test_portfolio_shows_only_a_current_billed_difference(self):
        self.assertEqual(self.bind().status_code, 302)
        for client in (self.client, self.read):
            view = client.get("/choose/")
            self.assertContains(view, "USD +2,400 unexplained")
            self.assertContains(client.get("/"), "USD +2,400 unexplained")
            self.assertEqual(view.context["attention"], 1)
        self.assertNotContains(self.signed_in(self.b).get("/choose/"), "2,400")
        response = self.read.post("/choose/", {"membership": self.reader.pk, "action": "service"})
        self.assertRedirects(response, URL)
        self.change("import", dict(rows=ROWS[:3]+[[ROWS[3][0], "47400"]], corrected=True))
        view = self.read.get("/choose/")
        self.assertNotContains(view, "USD +2,400 unexplained")
        self.assertContains(view, "$2,400 over · recorded")
        self.assertContains(view, "Recheck the bill")
        self.assertEqual(self.bind(usage=proof("usage", "47400")).status_code, 302)
        self.assertNotContains(self.read.get("/choose/"), "unexplained")

    def test_owner_to_reviewer_and_revision_bound_export(self):
        self.assertContains(self.client.get("/budget/"), "Check against bill")
        self.assertEqual(self.bind().status_code, 302)
        self.assertContains(self.read.get(URL), "+2,400")
        self.assertNotContains(self.read.get(URL), "Download close brief")
        self.assertEqual(self.read.post(URL, self.payload | dict(token=self.token(self.read))).status_code, 403)
        self.assertEqual(self.read.post(URL, dict(token=self.token(self.read), action="export")).status_code, 403)
        self.reader.can_export = True
        self.reader.save()
        report = self.read.post(URL, dict(token=self.token(self.read), action="export"))
        for phrase in ("USD +2400", "First forecast", "M123", "S123", "Row 5", "Total row 6"):
            self.assertContains(report, phrase)
        other = self.signed_in(self.b)
        self.assertNotContains(other.get(URL), "S123")
        self.assertEqual(other.post(URL, dict(action="export", token=self.token())).status_code, 409)
        self.reader.delete()
        self.assertEqual(self.read.get(URL).status_code, 403)

    def test_corrections_failed_replacement_and_delete(self):
        self.assertEqual(self.bind().status_code, 302)
        prior = self.token()
        for args in (dict(confirm=""), dict(usage=proof("usage", "1")),
                     dict(statement=proof("statement").replace("Pine", "ALL")),
                     dict(statement=proof("statement", "47400").replace("S123", "Changed"))):
            self.assertEqual(self.bind(**args).status_code, 422)
        self.assertContains(self.client.get(URL), "+2,400")
        self.change("import", dict(rows=ROWS[:3]+[[ROWS[-1][0], "47400"]], corrected=True))
        self.assertContains(self.client.get(URL), "no longer applies")
        self.assertEqual(self.client.post(URL, dict(token=prior, action="export")).status_code, 409)
        self.assertEqual(self.bind(usage=proof("usage", "47400")).status_code, 302)
        self.assertContains(self.client.get(URL), "totals agree")
        old = self.token()
        store.save(self.a, 3, bill("47400.000000000001", "182400.000000000001"))
        self.assertEqual(self.client.post(URL, dict(token=old, action="export")).status_code, 409)
        self.assertNotContains(self.client.get(URL), "totals agree")
        self.assertEqual(self.bind(bill=store.history(self.a)[0].pk, usage=proof("usage", "47400"),
                                   statement=proof("statement", "47400.000000000001")).status_code, 302)
        self.assertContains(self.client.get(URL), "+0.000000000001")
        old = self.token()
        store.erase(self.a, 5)
        self.assertEqual(self.bind(token=old).status_code, 409)
        self.assertNotContains(self.client.get(URL), "S123")
        self.assertFalse(store.history(self.a))

    def test_archive_cannot_change_statement_identity(self):
        self.assertEqual(self.bind().status_code, 302)
        self.change("archive", {})
        self.change("save", POLICY | dict(scope="Other / compute"))
        self.change("import", dict(rows=ROWS))
        self.assertEqual(self.bind(**{k: self.payload[k].replace("Cedar", "Other")
                                     for k in ("usage", "statement")}).status_code, 422)
        self.assertNotContains(self.client.get(URL), "S123")

    def test_serialized_writers_and_source_hold(self):
        clients = [self.signed_in(self.a) for _ in range(2)]
        tokens = list(map(self.token, clients))
        gate = Barrier(2)

        def submit(i):
            try:
                gate.wait(timeout=10)
                return clients[i].post(URL, self.payload | dict(token=tokens[i])).status_code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(submit, (0, 1))), [302, 409])
        old = self.token()
        with patch("enterprise.close_review.ingest.read", return_value=dict(
                connected=True, status="review", warning="Pending", version=1)):
            self.assertNotContains(self.client.get(URL), "S123")
            self.assertEqual(self.client.post(URL, dict(token=old, action="export")).status_code, 409)

    def test_two_offsetting_dates_reconcile_net_and_absolute_movement(self):
        rows = "date,provider,amount,currency\n" + "".join(
            f"{day},Pine,{value},USD\n" for (day, _), value in zip(ROWS, (45000, 45000, 42600, 47400)))
        statement = finance.parse((rows + ",Total,180000,USD\n").encode(), "csv")
        new = store.save(self.a, 1, statement)
        detail = proof("statement", "47400").replace("S2,45000", "S2,42600")
        self.assertEqual(self.bind(bill=new.pk, statement=detail).status_code, 302)
        for client in (self.client, self.read):
            screen = client.get(URL)
            self.assertContains(screen, "2 daily exceptions")
            self.assertContains(screen, "$4,800")
            self.assertContains(client.get("/"), "USD 4,800")
        result = self.client.post(URL, dict(action="export", token=self.token()))
        for line in ("Statement minus usage · USD 0", "Absolute movement · USD 4,800",
                     "2025-04-03 · USD -2400", "2025-04-04 · USD +2400"):
            self.assertContains(result, line)
        clean = store.save(self.a, 3, bill("45000", "180000"))
        self.assertEqual(self.bind(bill=clean.pk, statement=proof("statement")).status_code, 302)
        result = self.read.get(URL)
        self.assertContains(result, "0 daily exceptions")
        self.assertNotContains(result, "4,800")

    def test_offsetting_daily_differences_are_explicit(self):
        daily = [list(row) for row in ROWS]
        daily[0][1] = "47400"
        self.change("import", dict(rows=daily, corrected=True))
        self.assertEqual(self.bind(usage=proof("usage").replace("45000", "47400", 1)).status_code, 302)
        page = self.client.get(URL)
        for client in (self.client, self.read):
            overview = client.get("/choose/")
            self.assertContains(overview, "Same total, different days")
            self.assertContains(client.get("/"), "Same total, different days")
            self.assertNotContains(client.get("/"), "M123")
            self.assertEqual(overview.context["attention"], 1)
        for label in ("Same total, different days", "USD -2400", "USD +2400"):
            self.assertContains(page, label)
        self.assertContains(self.client.post(URL, dict(action="export", token=self.token())),
                            "Days with differences · 2")

    def test_preclose_note_survives_later_followups_but_not_archive(self):
        self.change("archive", {})
        self.now = self.now.replace(day=4)
        self.change("save", POLICY)
        self.change("import", dict(rows=ROWS[:3]))
        self.change("note", dict(note="Old plan", decision="plan"))
        self.change("note", dict(note="Paused <batch>", decision="reported"))
        self.now = self.now.replace(day=5)
        self.change("note", dict(note="Too late for this bill"))
        self.change("import", dict(rows=ROWS))
        for i in range(31):
            self.change("note", dict(note=f"After close {i}"))
        self.assertEqual(self.bind().status_code, 302)
        view = self.read.get(URL)
        for phrase in ("Paused &lt;batch&gt;", "Owner-reported action", "USD +2,400",
                       "Statement S123", "USD 182,400", "cannot prove"):
            self.assertContains(view, phrase)
        for phrase in ("After close", "Old plan", "Too late for this bill", "Paused <batch>"):
            self.assertNotContains(view, phrase)
        self.assertNotContains(self.signed_in(self.b).get(URL), "Paused")
        self.change("archive", {})
        self.change("save", POLICY)
        self.change("import", dict(rows=ROWS))
        self.assertEqual(self.bind().status_code, 302)
        self.assertNotContains(self.read.get(URL), "Paused")
        self.assertContains(self.read.get(URL), "No owner decision recorded")

    def test_note_before_first_outlook_cannot_borrow_a_later_one(self):
        self.change("archive", {})
        self.now = self.now.replace(day=4)
        self.change("save", POLICY)
        self.change("note", dict(note="Check capacity"))
        self.change("import", dict(rows=ROWS[:3]))
        self.now = self.now.replace(day=5)
        self.change("import", dict(rows=ROWS))
        self.assertEqual(self.bind().status_code, 302)
        view = self.client.get(URL)
        self.assertContains(view, "Check capacity")
        self.assertContains(view, "No eligible outlook accompanied")
        self.assertContains(view, "First forecast")
        self.assertNotContains(view, "Trace the decision")

    def test_prestart_and_held_notes_cannot_inherit_an_outlook(self):
        self.change("archive", {})
        self.now = self.now.replace(month=3, day=31)
        self.change("save", POLICY)
        self.change("note", dict(note="Future plan"))
        self.now = self.now.replace(month=4, day=5)
        self.change("import", dict(rows=ROWS))
        self.assertEqual(self.bind().status_code, 302)
        self.assertNotContains(self.read.get(URL), "Future plan")
        self.change("archive", {})
        self.now = self.now.replace(day=4)
        self.change("save", POLICY)
        self.change("import", dict(rows=ROWS[:3]))
        with patch("enterprise.ingest.read", return_value=dict(status="held")):
            self.change("note", dict(note="Check delivery"))
        self.now = self.now.replace(day=5)
        self.change("import", dict(rows=ROWS))
        self.assertEqual(self.bind().status_code, 302)
        view = self.read.get(URL)
        self.assertContains(view, "Check delivery")
        self.assertContains(view, "No outlook compared")
        self.assertNotContains(view, "Outlook at decision")

    def test_three_cycles_preserve_the_original_decision_and_rebind_only_after_review(self):
        self.change("archive", {})
        previous = ""
        for month in (5, 6, 7):
            stamp = f"2025-{month:02d}"
            label = f"Decision for {stamp}"
            self.now = self.now.replace(month=month, day=4)
            self.change("save", POLICY | dict(start=stamp+"-01", end=stamp+"-04"))
            rows = [[f"{stamp}-0{i}", "45000"] for i in range(1, 5)]
            issued = self.change("import", dict(rows=rows[:3]))
            self.change("note", dict(note=label, decision="plan"))
            self.now = self.now.replace(day=5)
            self.change("import", dict(rows=rows))
            raw = "date,provider,amount,currency\n" + "".join(
                f"{day},Pine,{47400 if i == 3 else value},USD\n" for i, (day, value) in enumerate(rows))
            self.a.workspace.refresh_from_db()
            revision = store.save(self.a, self.a.workspace.generation,
                                  finance.parse((raw+",Total,182400,USD\n").encode(), "csv"))
            def evidence(kind, last):
                return proof(kind, last).replace("2025-04", stamp).replace("123", str(120+month))
            fields = dict(bill=revision.pk, usage=evidence("usage", None), statement=evidence("statement", "47400"))
            self.assertEqual(self.bind(**fields).status_code, 302)
            first = self.read.get(URL)
            self.assertContains(first, "USD +2,400")
            self.assertContains(first, label)
            if previous:
                self.assertNotContains(first, previous)
            stale = self.token()
            self.change("import", dict(rows=rows[:3]+[[rows[3][0], "47400"]], corrected=True))
            self.assertEqual(self.client.post(URL, dict(action="export", token=stale)).status_code, 409)
            fields["usage"] = evidence("usage", "47400")
            self.assertEqual(self.bind(**fields).status_code, 302)
            corrected = self.read.get(URL)
            for phrase in (label, f"revision {issued['version']}", "$2,400 above", "totals agree", "cannot prove"):
                self.assertContains(corrected, phrase)
            self.change("archive", {})
            previous = label
        self.assertEqual(len(store.history(self.a)), 4)
