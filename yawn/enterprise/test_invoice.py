"""Month-only issuer controls exercised through the actual PostgreSQL workspace."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from urllib.parse import urlencode

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections

from evaluation.invoice94.panel import build, render
from pilot import finance, store
from . import parser, watch
from .models import Membership
from .test_ops import Rehearsal

URL = "/budget/invoice/"
NATIVE = "/budget/native/"
ROOT = Path(__file__).parents[1] / "evaluation/invoice94/example"
AWS = (ROOT / "invoice.json").read_bytes()
CUR = (ROOT / "cost.csv").read_bytes()


class Invoice(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("Fiction")
        self.c = self.signed_in(self.seat)

    def preview(self, raw=AWS, name="aws.json"):
        return self.c.post(URL, dict(action="preview", token=self.c.get(URL).context["token"],
                                     invoice=SimpleUploadedFile(name, raw)))

    def save(self, page, **extra):
        return self.c.post(URL, dict(action="save", confirm="yes", token=page.context["token"]) | extra)

    def costs(self, raw=CUR, limit="250000"):
        token = self.c.get(NATIVE).context["token"]
        page = self.c.post(NATIVE, dict(token=token, cost=SimpleUploadedFile("aws.csv", raw)))
        self.assertEqual(page.status_code, 200)
        response = self.c.post(NATIVE, dict(token=page.context["token"], corrected="yes",
                                           complete="yes", limit=limit))
        self.assertEqual(response.status_code, 302)

    def test_revised_pretax_gap_does_not_include_tax_or_budget_variance(self):
        self.costs(limit="230000")
        self.assertEqual(self.save(self.preview()).status_code, 302)
        amended = AWS.replace(b"242400", b"240600").replace(b"19392", b"19248").replace(b"261792", b"259848")
        pending = self.preview(amended)
        self.assertContains(pending, "Invoice v1 → Preview")
        self.assertEqual(self.save(pending, corrected="yes").status_code, 302)
        screen = self.c.get(URL)
        self.assertContains(screen, "Invoice v1 → v2")
        self.assertContains(screen, "+600 USD")
        self.assertContains(screen, "$10,000 over")
        details = dict(screen.context["invoice_change"]["rows"])
        self.assertEqual(details["Gap narrowed"], "1800")
        self.assertEqual(details["Tax change"], "-144")
        self.assertEqual(details["Invoice change including tax"], "-1944")
        brief = self.c.post(URL, dict(action="export", token=screen.context["token"]))
        self.assertContains(brief, "Remaining gap · USD +600")
        self.assertContains(brief, "Invoice change including tax · USD -1944")
        self.assertIn("2025-04-01-v2.txt", brief["Content-Disposition"])
        self.costs(CUR.replace(b"8000", b"8100", 1), limit="230000")
        self.assertNotContains(self.c.get(URL), "Gap narrowed")

    def test_invoice_first_cancellation_and_correction(self):
        self.assertEqual(self.save(self.preview()).status_code, 302)
        self.costs()
        match = self.c.get(URL)
        self.assertContains(match, "+2,400 USD")
        self.assertNotContains(match, "Download review")
        self.assertContains(self.c.get(URL+"?choose=1"), 'name="invoice"')
        self.assertEqual(self.save(match).status_code, 302)
        self.assertEqual(self.save(match).status_code, 409)
        old = self.c.get(URL).context["token"]
        self.assertContains(self.preview(AWS.replace(b"261792", b"261791")), "differs", status_code=422)
        self.assertContains(self.c.post(URL, dict(action="export", token=old)), "USD +2400")
        change = self.preview(AWS.replace(b"242400", b"242300").replace(b"261792", b"261692"))
        self.assertEqual(self.save(change).status_code, 422)
        self.assertEqual(self.save(change, corrected="yes").status_code, 302)
        self.assertEqual(self.c.post(URL, dict(token=old, action="export")).status_code, 409)
        self.assertContains(self.c.get(URL), "+2,300 USD")
        self.costs(CUR.replace(b"8000", b"8100", 1))
        page = self.c.get(URL)
        self.assertNotContains(page, "Download review")
        self.assertContains(page, "+2,200 USD")
        self.assertEqual(self.save(page).status_code, 302)
        token = self.c.get(URL).context["token"]
        store.erase(self.seat, 4)
        self.assertEqual(self.c.post(URL, dict(token=token, action="export")).status_code, 409)
        self.assertNotContains(self.c.get(URL), "9000000425")

    def test_reviewer_isolation_and_issued_accuracy(self):
        with patch("enterprise.native_review.timezone") as clock:
            clock.now.return_value = datetime(2025, 4, 8, tzinfo=timezone.utc)
            self.costs(b"\n".join(CUR.splitlines()[:8]))
        self.assertEqual(self.preview().status_code, 422)
        self.costs()
        self.assertEqual(self.save(self.preview()).status_code, 302)
        seat = Membership.objects.create(user=User.objects.create_user("Review"),
                                         workspace=self.seat.workspace, role="reviewer", can_export=False)
        reader = self.signed_in(seat)
        view = reader.get(URL)
        self.assertContains(view, "First forecast")
        self.assertContains(view, "+2,400 USD")
        self.assertNotContains(view, 'name="invoice"')
        def send(client, action):
            return client.post(URL, urlencode(dict(action=action, token=view.context["token"])),
                               content_type="application/x-www-form-urlencoded")
        for action in ("preview", "save", "export"):
            self.assertEqual(send(reader, action).status_code, 403)
        seat.can_export = True
        seat.save()
        self.assertContains(send(reader, "export"), "$240,000")
        other = self.signed_in(self.owner("Elsewhere"))
        self.assertNotContains(other.get(URL), "9000000425")
        self.assertEqual(other.post(URL, dict(action="export", token=view.context["token"])).status_code, 409)
        seat.delete()
        self.assertEqual(reader.get(URL).status_code, 403)

    def test_decision_uses_middle_forecast_and_rechecked_bill_only(self):
        # First and last outlooks differ from the eight-day outlook saved with the note.
        for day, rate in [(8, b"8100"), (9, b"8000"), (10, b"7500")]:
            now = datetime(2025, 4, day, tzinfo=timezone.utc)
            with patch("enterprise.native_review.timezone") as clock:
                clock.now.return_value = now
                self.costs(b"\n".join(CUR.splitlines()[:day]).replace(b",8000,", b"," + rate + b","))
            if day == 9:
                version = watch.read(self.seat)["version"]
                note = watch.change(self.seat, version, "note", dict(
                    note="Check job J7", decision="plan", followup="2025-04-11"), now=now)
        # One correction through cutoff and a later shortfall. Both differ from the invoice gap.
        corrected = CUR.replace(b",8000,", b",8100,", 1)
        self.costs(b",7800,".join(corrected.rsplit(b",8000,", 1)))
        preview = self.preview()
        self.assertNotContains(preview, "Check job J7")
        self.assertEqual(self.save(preview).status_code, 302)
        watch.change(self.seat, watch.read(self.seat)["version"], "note", dict(note="After close"))
        with patch("enterprise.watch_math.evaluate", side_effect=AssertionError("refitted")):
            page = self.c.get(URL)
            token = page.context["token"]
            download = self.c.post(URL, dict(action="export", token=token))
        for response in (page, download):
            for phrase in ("Check job J7", "Planned action", "Review due 2025-04-11",
                           f"revision {note['version']}", f"Issued 2025-04-09 00:00 UTC · revision {version}",
                           "$100 below", "$240,000", "+$100", "−$200", "$239,900",
                           "USD +2,500", "USD 19,392", "USD 261,792", "outside forecast error"):
                self.assertContains(response, phrase)
            self.assertNotContains(response, "After close")
        self.costs(CUR)
        self.assertNotContains(self.c.get(URL), "Check job J7")
        self.assertEqual(self.c.post(URL, dict(action="export", token=token)).status_code, 409)
        self.assertEqual(self.save(self.c.get(URL)).status_code, 302)
        self.assertContains(self.c.get(URL), "Recorded usage matched the outlook at that decision.")

    def test_unsupported_documents_never_become_evidence(self):
        self.costs()
        for bad in (AWS.replace(b"261792", b"261792.000"), AWS.replace(b"9000000425", b"9000000426"),
                    AWS.replace(b"111111111111", b"222222222222"), AWS.replace(b"USD", b"EUR"),
                    CUR, AWS.replace(b'\n}', b', "NextToken": NaN\n}')):
            self.assertEqual(self.preview(bad).status_code, 422)
        self.assertEqual(self.preview(b"%PDF-1.7\n", "empty.pdf").status_code, 422)
        with self.assertRaises(finance.Hold):
            parser.invoice(AWS.replace(b"InvoiceId", b"AccountId"), "json")

    def test_only_one_writer_can_bind(self):
        self.costs()
        clients = [self.signed_in(self.seat) for _ in range(2)]
        tokens = [c.post(URL, dict(token=c.get(URL).context["token"], action="preview",
                                   invoice=SimpleUploadedFile("bill.json", AWS))).context["token"] for c in clients]
        gate = Barrier(2)

        def submit(i):
            try:
                gate.wait(timeout=10)
                return clients[i].post(URL, dict(token=tokens[i], action="save", confirm="yes")).status_code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(submit, (0, 1))), [302, 409])

    def months(self, stale):
        import json
        for i in (0, 1):
            document, rows, _ = build(i)
            invoice = document["InvoiceSummaries"][0]
            account = invoice["AccountId"]
            invoice["AccountId"] = "111111111111"
            cost = render(rows).encode().replace(account.encode(), b"111111111111")
            self.costs(cost)
            self.assertEqual(self.save(self.preview(json.dumps(document).encode())).status_code, 302)
            if not i:
                if stale:
                    self.costs(cost.replace(b"1.00,", b"2.00,", 1))
                watch.change(self.seat, watch.read(self.seat)["version"], "archive", {})
        return self.c.get(URL)

    def test_unequal_months(self):
        self.assertContains(self.months(False), "31 days versus 28 days")

    def test_superseded_month_is_not_compared(self):
        self.assertNotContains(self.months(True), "Previous month")
