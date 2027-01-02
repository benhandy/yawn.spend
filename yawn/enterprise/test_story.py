"""Real saved evidence, correction, stale window, export and read-only boundaries."""
import gzip
from hashlib import sha256
from io import BytesIO
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth.models import User
from django.test import SimpleTestCase
from evaluation.files97.verify import pack
from evaluation.review98.cedar import documents
from evaluation.review98.verify import verify
from . import full_bill, month_story
from .models import Membership
from .test_ops import Rehearsal
from .test_full import AZ, FIX, MAY, ROOT, URL, post, preview, save


class Scenarios(SimpleTestCase):
    def test_panel(self):
        verify()

    def test_compressed_control(self):
        doc = (ROOT/"multi95/example/azure.json").read_bytes()
        body = b'{"value":[' + doc + b']}'
        gz = gzip.compress(body)
        result = full_bill.stream(BytesIO(pack({"azure.csv": AZ, "invoice.json.gz": gz})), local=True)
        self.assertEqual(result["control"]["gzip_digest"], sha256(gz).hexdigest())
        self.assertEqual(result["control"]["digest"], sha256(body).hexdigest())
        for invalid in (body.replace(b']}', b'], "nextLink":"more"}'), gz + gz, b'{"value":[]}'):
            with self.assertRaises(ValueError):
                full_bill.stream(BytesIO(pack({"azure.csv": AZ, "invoice.json.gz": invalid})), local=True)

    def test_one_observed_shift(self):
        days = {i: 200 if i <= 15 else 400 for i in range(1, 31)}
        self.assertEqual(full_bill.daily_step(days, 30)["day"], 16)
        self.assertIsNone(full_bill.daily_step(dict(days, **{"31": 0}), 30))
        self.assertIsNone(full_bill.daily_step({**days, 9: 1}, 30))
        del days[14]
        self.assertIsNone(full_bill.daily_step(days, 30))

    def test_no_false_zero(self):
        result = full_bill.read(AZ.replace(b"Azure OpenAI", b"SomethingElse"))
        self.assertEqual(month_story.findings(result, None, None)["items_list"][0]["key"], "absent")
        bars = month_story.findings(result, None, None)["lookup"]["total"]["bars"]
        self.assertNotIn("Direct AI", [label for label, _, _ in bars])


class Story(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("Cedar")
        self.c = self.signed_in(self.seat)

    def test_pair(self):
        c = self.c
        march, april = [pack(documents(x)) for x in ("march", "april")]
        self.assertEqual(save(c, march).status_code, 302)
        bad = documents("april")
        del bad["part0.csv.gz"]
        self.assertEqual(preview(c, pack(bad)).status_code, 422)
        candidate = preview(c, april)
        self.assertContains(candidate, "7,240 USD difference")
        changed = pack(dict(documents("april"), **{"april.json": (ROOT/"multi95/example/azure.json").read_bytes()}))
        self.assertEqual(post(c, candidate, "save", changed, confirm="yes").status_code, 409)
        self.assertEqual(len(c.get(URL).context["menu"]), 1)
        self.assertEqual(post(c, candidate, "save", april, confirm="yes").status_code, 302)
        page = c.get(URL)
        link = URL + page.context["review_url"]
        self.assertContains(page, "+56,000 USD")
        self.assertContains(page, "-6,400 USD")
        self.assertContains(page, "April 16")
        self.assertContains(page, "5,500 USD to 6,500 USD a day")
        proof = c.get(link+"&ref=invoice")
        self.assertEqual(proof.context["evidence"]["count"], 90)
        self.assertContains(proof, "part2.csv.gz · CSV row 31")
        self.assertContains(c.get(link+"&ref=change&side=prior"), "march.csv.gz · CSV row 32")
        self.assertEqual(c.get(link+"&ref=change&block=9").status_code, 409)
        self.assertEqual(c.get(link+"&ref=fake").status_code, 409)
        self.assertContains(post(c, page, "export"), "7,240 USD")
        other = self.signed_in(self.owner("Birch"))
        self.assertEqual(other.get(link+"&ref=invoice").status_code, 409)
        reader = Membership.objects.create(workspace=self.seat.workspace, role="reviewer", can_export=False,
                                           user=User.objects.create_user("Review"))
        r = self.signed_in(reader)
        self.assertContains(r.get(link+"&ref=driver"), "part0.csv.gz")
        self.assertEqual(post(r, r.get(link), "export").status_code, 403)
        reader.delete()
        self.assertNotEqual(r.get(link+"&ref=invoice").status_code, 200)

    def test_changed_monitor_cannot_silently_rewrite_download(self):
        save(self.c)
        page = self.c.get(URL)
        with patch("enterprise.month_context.note", return_value="New daily evidence"):
            self.assertEqual(post(self.c, page, "export").status_code, 409)
            self.assertContains(post(self.c, self.c.get(URL), "export"), "New daily evidence")

    def test_superseded_control_cannot_return_rewrapped(self):
        c = self.c
        files = documents("april")
        save(c, pack(files))
        revised = (ROOT/"multi95/example/azure.json").read_bytes()
        candidate = post(c, c.get(URL), "invoice", revised)
        self.assertEqual(post(c, candidate, "match", corrected="yes", confirm="yes").status_code, 302)
        old = b'{"value":[' + files["april.json"] + b']}'
        self.assertEqual(post(c, c.get(URL), "invoice", old).status_code, 422)
        self.assertContains(c.get(URL), "0 USD difference")

    def test_revised_comparison(self):
        c = self.c
        save(c)
        save(c, MAY)
        old = c.get(URL)
        url = URL + old.context["review_url"]
        save(c, FIX, corrected="yes")
        self.assertContains(c.get(URL), "+6,400 USD")
        self.assertContains(c.get(url), "+6,500 USD")
        self.assertContains(c.get(url+"&ref=change&side=prior"), "180,000 USD")
        self.assertNotContains(c.get(url), "Download brief")
        self.assertEqual(post(c, old, "export").status_code, 409)

    def test_invalid_pdf_no_revision(self):
        save(self.c)
        response = self.c.post(URL, dict(action="invoice", token=self.c.get(URL).context["token"],
                                         source=SimpleUploadedFile("empty.pdf", b"%PDF-1.7\n")))
        self.assertEqual(response.status_code, 422)
        self.assertIsNone(self.c.get(URL).context["invoice"])

    def test_rate_evidence_survives_save_but_cannot_rebind(self):
        from evaluation.pair99.measured import example
        c = self.c
        files = example()
        raw = pack(files)
        candidate = preview(c, raw)
        self.assertContains(candidate, "Billing identity matches")
        files["measured.csv"] = files["measured.csv"].replace(b"400000,1K Tokens,0.01", b"200000,1K Tokens,0.02")
        self.assertEqual(post(c, candidate, "save", pack(files), confirm="yes").status_code, 409)
        self.assertEqual(save(c, raw).status_code, 302)
        page = c.get(URL)
        link = URL + page.context["review_url"]
        for suffix in ("&ref=ai", "&rows=2"):
            self.assertContains(c.get(link + suffix), "Quantity 400,000 × USD 0.01 per billing unit (1K Tokens)")
        brief = post(c, page, "export")
        self.assertContains(brief, "agrees on 31 direct AI rows")
        self.assertContains(brief, "Invoice file march.json")
        self.assertContains(brief, sha256(files["march.json"]).hexdigest())
