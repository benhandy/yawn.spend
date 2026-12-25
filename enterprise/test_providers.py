"""Provider checks on the PostgreSQL application with synthetic evidence only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from threading import Barrier
from urllib.parse import urlencode

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections

from pilot import store
from . import azure_invoice, monthly, parser, watch
from .models import Membership
from .test_ops import Rehearsal

URL = "/budget/providers/"
ROOT = Path(__file__).parents[1] / "evaluation/multi95/example"
DOC = (ROOT / "azure.json").read_bytes()
CSV = (ROOT / "azure.csv").read_bytes()


def preview(c, raw, page=None):
    return c.post(URL, dict(action="preview", token=(page or c.get(URL)).context["token"],
                            document=SimpleUploadedFile("export", raw)))


def submit(c, page, action="save", **extra):
    return c.post(URL, urlencode(dict(action=action, token=page.context["token"], confirm="yes", **extra)),
                  content_type="application/x-www-form-urlencoded")


class Providers(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("Cedar")
        self.c = self.signed_in(self.seat)

    def test_recovery_and_correction(self):
        c = self.c
        held = preview(c, CSV.replace(b"BP-444", b"BP-123"), preview(c, DOC))
        self.assertEqual(held.status_code, 422)
        pair = preview(c, CSV, held)
        self.assertContains(pair, "9,000 USD")
        self.assertEqual(submit(c, pair).status_code, 302)
        self.assertEqual(submit(c, pair).status_code, 409)
        old = c.get(URL)
        self.assertContains(submit(c, old, "export"), "Row 31")
        self.assertEqual(preview(c, DOC, preview(c, CSV)).status_code, 422)
        revised = preview(c, DOC, preview(c, CSV.replace(b"5500", b"5600", 1)))
        self.assertEqual(submit(c, revised).status_code, 422)
        self.assertEqual(submit(c, revised, corrected="yes").status_code, 302)
        self.assertEqual(submit(c, old, "export").status_code, 409)
        self.assertContains(c.get(URL), "8,900 USD")
        self.assertFalse(watch.read(self.seat)["history"])
        stale = preview(c, DOC)
        store.erase(self.seat, 2)
        self.assertEqual(preview(c, CSV, stale).status_code, 409)
        self.assertNotContains(c.get(URL), "G95000425")

    def test_tenant_and_reviewer(self):
        c = self.c
        self.assertEqual(submit(c, preview(c, DOC, preview(c, CSV))).status_code, 302)
        seat = Membership.objects.create(user=User.objects.create_user("Review"),
                                         workspace=self.seat.workspace, role="reviewer", can_export=False)
        reader = self.signed_in(seat)
        page = reader.get(URL)
        self.assertContains(page, "9,000 USD")
        self.assertNotContains(page, 'type="file"')
        for action in ("save", "preview", "export"):
            self.assertEqual(submit(reader, page, action).status_code, 403)
        seat.can_export = True
        seat.save()
        self.assertContains(submit(reader, page, "export"), "G95000425")
        seat.delete()
        self.assertEqual(reader.get(URL).status_code, 403)
        other = self.signed_in(self.owner("Other"))
        self.assertNotContains(other.get(URL), "G95000425")
        self.assertEqual(submit(other, c.get(URL), "export").status_code, 409)
        bill, costs = (x.replace(b"CEDAR-427", b"OTHER-222") for x in (DOC, CSV))
        self.assertEqual(submit(other, preview(other, bill, preview(other, costs))).status_code, 302)
        self.assertNotContains(c.get(URL), "OTHER-222")

    def test_racing_reviews(self):
        clients = [self.signed_in(self.seat) for _ in range(2)]
        pairs = [preview(c, CSV, preview(c, DOC)) for c in clients]
        gate = Barrier(2)

        def save(i):
            try:
                gate.wait(timeout=10)
                return submit(clients[i], pairs[i]).status_code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(save, (0, 1))), [302, 409])

    def test_daily_costs_are_transient(self):
        for name, expected in (("openai", "6,400.25"), ("claude", "7,880.1223")):
            raw = (ROOT / (name + ".json")).read_bytes()
            self.assertContains(preview(self.c, raw), expected)
            self.assertEqual(preview(self.c, raw.replace(b"false", b"true")).status_code, 422)
            self.assertNotContains(self.c.get(URL), expected)
        self.assertFalse(watch.read(self.seat)["history"])

    def test_provider_subscription_and_meter_conflicts(self):
        for field, value in ((b"provider", b"AWS"), (b"provider", b"Marketplace"),
                             (b"ResourceId", b"/subscriptions/other/providers/X")):
            raw = b"\n".join(line+b","+ (value if i else field) for i, line in enumerate(CSV.splitlines()))
            with self.assertRaises(ValueError):
                azure_invoice.compare(DOC, raw)
        pair = parser.provider(DOC) | parser.provider(CSV)
        today = date(2025, 5, 1)
        double = CSV + b"\n".join(CSV.splitlines()[1:]).replace(b"METER-4", b"METER-5")
        prior = monthly.evaluate(pair | parser.provider(double), [], today)
        with self.assertRaises(ValueError):
            monthly.evaluate(pair, [prior], today)

    def test_api_units_and_incomplete_daily_pages(self):
        import json
        from .provider_cost import parse
        for name, expected in (("openai", "6400.25"), ("claude", "7880.1223")):
            doc = json.loads((ROOT / (name + ".json")).read_text())
            row = doc["data"][0]
            if name == "openai":
                row["results"][0]["list_amount"] = None
            self.assertEqual(parse(json.dumps(doc).encode())["reading"]["cost"], expected)
            for change in (dict(data=[row, row]), dict(next_page="after"), dict(has_more=True)):
                with self.assertRaises(ValueError):
                    parse(json.dumps(doc | change).encode())
            if name == "openai":
                row["results"][0]["amount"]["currency"] = "eur"
            else:
                row["cost"]["amount"] = "0.000000000001"
            with self.assertRaises(ValueError):
                parse(json.dumps(doc).encode())

    def test_month_change_uses_latest_prior(self):
        c = self.c
        self.assertEqual(submit(c, preview(c, DOC, preview(c, CSV))).status_code, 302)
        may = DOC.replace(b"2025-04-30", b"2025-05-31").replace(b"2025-04-", b"2025-05-").replace(b"G95000425", b"G95000525")
        costs = (CSV + CSV.splitlines()[-1].replace(b",04/30/2025,SUB", b",04/31/2025,SUB"))
        costs = costs.replace(b",04/", b",05/").replace(b"05/30/2025,05/", b"05/31/2025,05/")
        costs = costs.replace(b"G95000425", b"G95000525")
        self.assertEqual(submit(c, preview(c, may, preview(c, costs))).status_code, 302)
        self.assertContains(c.get(URL), "+6,500 USD")
        prior = preview(c, DOC, preview(c, CSV.replace(b"5500", b"5600", 1)))
        self.assertEqual(submit(c, prior, corrected="yes").status_code, 302)
        self.assertContains(c.get(URL), "+6,400 USD")
