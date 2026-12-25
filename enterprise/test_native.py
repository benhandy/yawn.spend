"""Run against the PostgreSQL workspace and the isolated production readers."""
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile

from pilot import finance, store
from . import parser, watch
from .models import Membership
from .test_ops import Rehearsal

FILES = Path(__file__).parents[1] / "evaluation/native93/example"
CUR = (FILES / "cur.csv").read_bytes()
FOCUS = (FILES / "focus.csv").read_bytes()
BILL = (FILES / "statement.csv").read_bytes()
URL = "/budget/native/"
CLOSE = "/budget/close/"


class Native(Rehearsal):
    def setUp(self):
        super().setUp()
        self.owner_seat = self.owner("Cloud")
        self.c = self.signed_in(self.owner_seat)

    def preview(self, raw=CUR):
        return self.c.post(URL, dict(token=self.c.get(URL).context["token"],
                                     cost=SimpleUploadedFile("original.csv", raw)))

    def accept(self, page, **kw):
        return self.c.post(URL, dict(token=page.context["token"], complete="yes", limit="250000") | kw)

    def close(self, **kw):
        return self.c.post(CLOSE, dict(token=self.c.get(CLOSE).context["token"],
                                     confirm="yes", bill=self.bill.pk, action="bind") | kw)

    def test_close_correction_and_erasure(self):
        preview = self.preview()
        self.assertContains(preview, "AmazonBedrock")
        self.assertEqual(self.accept(preview, limit="0").status_code, 422)
        self.assertFalse(watch.read(self.owner_seat)["policy"])
        self.assertEqual(self.accept(preview).status_code, 302)
        self.assertEqual(self.accept(preview).status_code, 409)
        self.assertContains(self.preview(), "already saved", status_code=422)
        self.bill = store.save(self.owner_seat, 0, parser.parse(BILL, "csv"))
        self.assertEqual(self.close(usage="override").status_code, 409)
        self.assertEqual(self.close(statement="override").status_code, 409)
        self.assertEqual(self.close().status_code, 302)
        old = self.c.get(CLOSE)
        self.assertContains(old, "+2,400")
        brief = self.c.post(CLOSE, dict(token=old.context["token"], action="export"))
        for text in ("Cost file SHA-256", "Statement file SHA-256", "line24", "usage row 25", "USD +2400"):
            self.assertContains(brief, text)
        self.assertEqual(self.preview(FOCUS).status_code, 422)
        self.assertEqual(self.preview(CUR.replace(b"8000", b"8.001")).status_code, 422)
        self.assertContains(self.c.get(CLOSE), "+2,400")
        change = self.preview(CUR.replace(b"8000", b"8001", 1))
        self.assertEqual(self.accept(change).status_code, 422)
        self.assertEqual(self.accept(change, corrected="yes").status_code, 302)
        self.assertEqual(self.c.post(CLOSE, dict(token=old.context["token"], action="export")).status_code, 409)
        self.assertContains(self.c.get(CLOSE), "no longer applies")
        self.assertEqual(self.close().status_code, 302)
        self.assertContains(self.c.get(CLOSE), "+2,399")
        pending = self.preview()
        store.erase(self.owner_seat, 3)
        self.assertEqual(self.accept(pending, corrected="yes").status_code, 409)
        self.assertNotContains(self.c.get("/budget/"), "AmazonBedrock")

    def test_isolation_and_revocation(self):
        page = self.preview(FOCUS)
        other = self.signed_in(self.owner("Elsewhere"))
        self.assertEqual(other.post(URL, dict(token=page.context["token"], complete="yes")).status_code, 409)
        self.assertEqual(self.accept(page).status_code, 302)
        self.assertNotContains(other.get("/budget/"), "sub42")
        seat = Membership.objects.create(workspace=self.owner_seat.workspace, role="reviewer",
                                          user=User.objects.create_user("Viewer"))
        reader = self.signed_in(seat)
        self.assertContains(reader.get("/budget/"), "sub42")
        self.assertEqual(reader.get(URL).status_code, 403)
        self.assertEqual(reader.post(URL, dict(token=page.context["token"])).status_code, 403)
        seat.delete()
        self.assertEqual(reader.get("/budget/").status_code, 403)

    def test_preserve_forecast_and_recognize_return(self):
        first = b"\n".join(CUR.splitlines()[:5])
        with patch("enterprise.native_review.timezone") as clock:
            clock.now.return_value = datetime(2025, 4, 5, tzinfo=timezone.utc)
            self.assertEqual(self.accept(self.preview(first)).status_code, 302)
        forecast = watch.read(self.owner_seat)["original"]
        self.assertTrue(forecast)
        self.assertEqual(self.accept(self.preview()).status_code, 302)
        state = watch.read(self.owner_seat)
        self.assertEqual(forecast, state["original"])
        with self.assertRaises(ValueError):
            watch.change(self.owner_seat, state["version"], "import", dict(rows=state["rows"]))
        watch.change(self.owner_seat, state["version"], "archive", {})
        june = CUR.replace(b"2025-04", b"2025-06").replace(b"2025-05", b"2025-07")
        page = self.preview(june)
        self.assertContains(page, "Same account")
        self.assertEqual(self.accept(page).status_code, 302)

    def test_statement_control_and_mismatched_provider(self):
        for raw in (BILL.replace(b"242400", b"242401"), BILL.replace(b",Total,", b",Due,"),
                    BILL.replace(b"b24,", b"b23,"), BILL.replace(b"USD", b"EUR", 1)):
            with self.assertRaises(finance.Hold):
                parser.parse(raw, "csv")
        self.assertEqual(self.accept(self.preview()).status_code, 302)
        self.bill = store.save(self.owner_seat, 0, parser.parse(BILL.replace(b",AWS,", b",Other,"), "csv"))
        self.assertContains(self.close(), "Check the provider", status_code=422)

    def test_formatted_repeats_and_financial_extensions(self):
        from .native_cost import project
        first = FOCUS.splitlines()[1]
        with self.assertRaises(ValueError):
            project(FOCUS + first.replace(b"00Z", b"00.0Z") + b".00\n")
        for field in (b"pricing/AppliedCredit", b"product/InvoiceTotal", b"projectId"):
            with self.assertRaises(ValueError):
                project(b"\n".join(line + b"," + (field if not i else b"1")
                                   for i, line in enumerate(CUR.splitlines())))
        raw = b"\n".join(line + (b",ResourceId" if not i else b",a")
                          for i, line in enumerate(FOCUS.splitlines()))
        self.assertEqual(project(raw + b"\n" + first + b",b")["total"], "248000")

    def test_unidentified_series_cannot_cross_scope(self):
        from .periods import inspectable, validate
        from types import SimpleNamespace
        data = parser.parse(BILL, "csv")
        plain = dict(data)
        del plain["identity"]
        for left, right in ((data, plain), (plain, data)):
            history = [SimpleNamespace(data=left)]
            with self.assertRaises(finance.Hold):
                validate(right, history)
            later = dict(right, start="2025-06-01", end="2025-06-30")
            self.assertFalse(inspectable(later, history))
            with self.assertRaises(finance.Hold):
                validate(later, history)

    def test_commitment_columns_and_split_source_coordinates(self):
        from .native_cost import project
        raw = b"\n".join(line + (b",CommitmentDiscountId" if not i else b",")
                         for i, line in enumerate(FOCUS.splitlines()))
        self.assertEqual(project(raw)["total"], "240000")
        with self.assertRaises(ValueError):
            project(raw + b"plan")
        lines = CUR.splitlines()
        original = lines[24]
        lines[24] = original.replace(b"8000", b"4000.000000000001")
        lines.append(original.replace(b"line24", b"second").replace(b"8000", b"3999.999999999999"))
        self.assertEqual(self.accept(self.preview(b"\n".join(lines))).status_code, 302)
        self.bill = store.save(self.owner_seat, 0, parser.parse(BILL, "csv"))
        self.assertEqual(self.close().status_code, 302)
        result = self.c.get(CLOSE)
        self.assertContains(result, "Usage row 25, 32")
        self.assertContains(result, "Recorded 8,000 · billed 10,400")
