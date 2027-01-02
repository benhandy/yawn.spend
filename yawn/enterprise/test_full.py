"""Exercise the complete-file route over PostgreSQL, including owner uploads."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from urllib.parse import urlencode

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections

from pilot import store
from . import full_bill, watch
from .models import Membership
from .test_ops import Rehearsal

URL = "/budget/full/"
ROOT = Path(__file__).resolve().parents[1]/"evaluation"
EX = ROOT/"full96/example"
AZ = (EX/"azure-full.csv").read_bytes()
AWS = (EX/"aws-full.csv").read_bytes()
FIX = (EX/"corrected.csv").read_bytes()
MAY = (EX/"may.csv").read_bytes()


def post(c, page, action, raw=None, **kw):
    form = dict(action=action, token=page.context["token"], **kw)
    if raw:
        return c.post(URL, dict(form, source=SimpleUploadedFile("file.csv", raw)))
    return c.post(URL, urlencode(form), content_type="application/x-www-form-urlencoded")


def preview(c, raw=AZ):
    return post(c, c.get(URL), "preview", raw)


def save(c, raw=AZ, **kw):
    return post(c, preview(c, raw), "save", raw, confirm="yes", **kw)


class Full(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("Cedar")
        self.c = self.signed_in(self.seat)

    def test_check_and_correct(self):
        c = self.c
        self.assertEqual(post(c, preview(c), "save", FIX, confirm="yes").status_code, 409)
        self.assertEqual(save(c).status_code, 302)
        old = c.get(URL)
        self.assertContains(old, "180,000")
        self.assertEqual(preview(c).status_code, 422)
        self.assertContains(c.get(URL+"?rows=91"), "Row 91")
        doc = (ROOT/"multi95/example/azure.json").read_bytes()
        self.assertEqual(post(c, old, "invoice", doc.replace(b"BP-444", b"BP-999")).status_code, 422)
        page = post(c, old, "invoice", doc)
        self.assertContains(page, "0 USD difference")
        self.assertEqual(post(c, page, "match", confirm="yes").status_code, 302)
        self.assertEqual(post(c, old, "export").status_code, 409)
        self.assertContains(post(c, c.get(URL), "export"), "Pretax less report 0")
        self.assertEqual(save(c, MAY).status_code, 302)
        may = c.get(URL).context["selected"]
        self.assertContains(c.get(URL), "+6,500 USD")
        self.assertEqual(save(c, FIX).status_code, 422)
        self.assertEqual(save(c, FIX, corrected="yes").status_code, 302)
        self.assertContains(c.get(URL), "+6,400 USD")
        self.assertContains(c.get(URL+f"?review={may.pk}"), "+6,400 USD")
        self.assertFalse(watch.read(self.seat)["history"])

    def test_aws_and_roles(self):
        c = self.c
        self.assertEqual(save(c, AWS).status_code, 302)
        page = post(c, c.get(URL), "invoice", (ROOT/"invoice94/example/invoice.json").read_bytes(), provider="AWS")
        self.assertContains(page, "0 USD difference")
        self.assertEqual(post(c, page, "match", confirm="yes").status_code, 302)
        reader = Membership.objects.create(workspace=self.seat.workspace, role="reviewer", can_export=False,
                                           user=User.objects.create_user("Review"))
        r = self.signed_in(reader)
        self.assertContains(r.get(URL), "240,000")
        for action in ("preview", "save", "invoice", "match", "export"):
            self.assertEqual(post(r, r.get(URL), action).status_code, 403)
        reader.can_export = True
        reader.save()
        self.assertContains(post(r, r.get(URL), "export"), "AmazonBedrock")
        other = self.signed_in(self.owner("Other"))
        self.assertNotContains(other.get(URL), "240,000")
        self.assertEqual(post(other, c.get(URL), "export").status_code, 409)
        self.assertEqual(save(other, AZ).status_code, 302)
        self.assertNotContains(c.get(URL), "180,000")
        reader.delete()
        self.assertEqual(r.get(URL).status_code, 403)
        stale = preview(c)
        store.erase(self.seat, 2)
        self.assertEqual(post(c, stale, "save", AZ, confirm="yes").status_code, 409)
        self.assertNotContains(c.get(URL), "240,000")

    def test_posting_scope(self):
        for source in (AZ, AWS):
            report = full_bill.read(source)
            self.assertTrue(report["comparable"])
            self.assertFalse(full_bill.read(b"\n".join(source.splitlines()[:-1]))["comparable"])
        paid = AZ.replace(b"Usage,USD,OnDemand,5500", b"Refund,USD,OnDemand,-40", 1)
        report = full_bill.read(paid)
        self.assertEqual((report["ai"], report["exception"], report["total"]), ("174500", "-40", "183460"))
        self.assertFalse(report["comparable"])

    def test_concurrent_replacement(self):
        self.assertEqual(save(self.c).status_code, 302)
        clients = [self.signed_in(self.seat) for _ in range(2)]
        pages = [preview(c, FIX) for c in clients]
        gate = Barrier(2)
        def submit(i):
            try:
                gate.wait(timeout=10)
                return post(clients[i], pages[i], "save", FIX, confirm="yes", corrected="yes").status_code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(submit, (0, 1))), [302, 409])

    def test_conflicting_attribution(self):
        for source, name, val in ((AWS, "product/servicecode", "AmazonS3"), (AWS, "lineItem/UsageAmount", "-5"),
                                  (AZ, "consumedService", "Microsoft.Storage"), (AZ, "quantity", "-100")):
            rows = [line+b","+(name if not i else val).encode() for i, line in enumerate(source.splitlines())]
            with self.assertRaises(ValueError):
                full_bill.read(b"\n".join(rows))
        with self.assertRaises(ValueError):
            full_bill.read(AZ.replace(b"Microsoft.CognitiveServices", b"Microsoft.Storage"))

    def test_correction_cannot_drop_resource(self):
        from .full_history import replacement
        two = AZ + AZ.splitlines()[1].replace(b"000000000001", b"000000000099")
        old = full_bill.read(two)
        with self.assertRaises(ValueError):
            replacement(old, full_bill.read(AZ))
        replacement(old, full_bill.read(two.replace(b",5500,", b",5501,", 1)))

    def test_two_providers_in_one_month(self):
        c = self.c
        for file, provider, name in [(AZ, "Azure", "multi95/example/azure.json"),
                                     (AWS, "AWS", "invoice94/example/invoice.json")]:
            self.assertEqual(save(c, file).status_code, 302)
            page = post(c, c.get(URL), "invoice", (ROOT/name).read_bytes(), provider=provider)
            self.assertContains(page, "0 USD difference")
            self.assertEqual(post(c, page, "match", confirm="yes").status_code, 302)

    def test_switcher_shows_latest_per_provider_and_rejects_wrong_workspace_and_revision(self):
        self.assertEqual(save(self.c, AWS).status_code, 302)
        aws = self.c.get(URL).context["selected"]
        self.assertEqual(save(self.c, AZ).status_code, 302)
        azure = self.c.get(URL).context["selected"]
        switch = self.c.get("/choose/")
        self.assertContains(switch, "Invoice not linked", count=2)
        self.assertContains(switch, "Latest bill · AWS")
        self.assertContains(switch, "Latest bill · Azure")
        request = dict(bill=aws.pk, membership=self.seat.pk)
        self.assertRedirects(self.c.post("/choose/", request), URL+f"?review={aws.pk}")
        other = self.owner("Another")
        self.assertEqual(self.signed_in(other).post("/choose/", dict(request, membership=other.pk)).status_code, 404)
        self.assertEqual(save(self.c, FIX, corrected="yes").status_code, 302)
        self.assertEqual(self.c.post("/choose/", dict(request, bill=azure.pk)).status_code, 404)
