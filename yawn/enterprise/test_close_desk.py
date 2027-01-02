"""A review is only a close when the current evidence, peer and owner agree."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from hashlib import sha256
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connections
from django.utils import timezone

from pilot import store
from .models import Membership
from .test_ops import Rehearsal
from .test_full import URL, AZ, MAY, post, save
from .test_briefs import OPEN, MATCH


class MonthEnd(Rehearsal):
    def setUp(self):
        super().setUp()
        self.s = self.owner("Fictional")
        self.c = self.signed_in(self.s)
        self.peer = Membership.objects.create(workspace=self.s.workspace, role="reviewer",
                                               user=User.objects.create_user("Independent"), can_export=False)
        self.r = self.signed_in(self.peer)
        self.assertEqual(save(self.c).status_code, 302)
        self.match(MATCH)

    def test_desk_names_the_month_and_review_in_each_evidence_link(self):
        page = self.c.get("/desk/")
        row = page.context["months"][0]
        self.assertContains(page, f'aria-label="Evidence · v{row.revision} · {row.provider} · '
                                  f'{row.month:%B %Y} · Review {row.pk}"')
        self.assertContains(page, "All recorded charges before tax")

    def match(self, doc, source=URL):
        c = self.c
        page = post(c, c.get(source), "invoice", doc)
        self.assertEqual(page.status_code, 200)
        self.review = post(c, page, "match", confirm="yes", corrected="yes").url
        self.link = f"/desk/{c.get(self.review).context['selected'].pk}/"

    def send(self, action, *, path=None, user=None, page=None, **kw):
        c, url = user or self.c, path or self.link
        token = (page or c.get(url)).context["token"]
        return c.post(url, dict(action=action, token=token, **kw))

    def verify(self, conclusion="verified"):
        self.assertEqual(self.send("request", assignee=self.peer.pk,
                         due=timezone.now().date()+timedelta(days=2)).status_code, 302)
        case = self.r.get(self.link).context["row"].check
        path = f"/cases/{case.pk}/"
        self.assertEqual(self.send("respond", path=path, user=self.r, finding=conclusion,
                         confirm="yes", note="Checked the selected invoice.").status_code, 302)
        self.assertEqual(self.send("resolve", path=path, confirm="yes", note="Recorded.").status_code, 302)
        return path

    def close(self):
        self.assertEqual(self.send("close", confirm="yes").status_code, 302)
        row = self.c.get(self.link).context["row"]
        self.assertTrue(row.closed)
        return row

    def test_holds_and_receipt_permissions(self):
        self.assertEqual(self.send("close", confirm="yes").status_code, 409)
        self.assertEqual(self.send("target", amount="-1").status_code, 422)
        self.assertEqual(self.send("target", amount="1", user=self.r).status_code, 403)
        self.assertEqual(self.send("request", assignee=self.s.pk).status_code, 422)
        self.verify("disputed")
        self.assertEqual(self.send("close", confirm="yes").status_code, 409)
        self.verify()
        old = self.c.get(self.link)
        self.assertEqual(self.send("target", amount="179999.999999999999").status_code, 302)
        self.assertEqual(self.send("close", confirm="yes", page=old).status_code, 409)
        self.assertEqual(self.send("close", confirm="yes", user=self.r).status_code, 403)
        row = self.close()
        link = self.link + f"?receipt={row.last.pk}"
        self.assertEqual(self.r.get(link).status_code, 403)
        other = self.signed_in(self.owner("Other"))
        self.assertEqual(other.get(link).status_code, 404)
        self.assertEqual(other.post(self.link, {"action":"close"}).status_code, 404)
        doc = self.c.get(row.issue.url + "?download=1").content
        self.assertIn(b"0.000000000001 USD above target", doc)
        receipt = self.c.get(link).json()
        self.assertTrue(receipt["current_at_download"])
        self.assertEqual(receipt["record"]["document_sha256"], sha256(doc).hexdigest())
        self.assertEqual(self.send("target", amount="1").status_code, 409)
        self.assertEqual(self.send("reopen", note="Check tax.").status_code, 302)
        self.assertFalse(self.c.get(link).json()["current_at_download"])
        self.assertEqual(self.send("target", amount="181000").status_code, 302)
        self.assertEqual(self.close().issue.number, 2)
        self.assertEqual(self.c.get(row.issue.url + "?download=1").content, doc)
        self.s.workspace.refresh_from_db()
        store.erase(self.s, self.s.workspace.generation)
        self.assertEqual(self.c.get(link).status_code, 404)

    def test_rollback_revocation_and_race(self):
        self.verify()
        with patch("enterprise.close_book.record", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.send("close", confirm="yes")
        self.assertIsNone(self.c.get(self.link).context["row"].issue)
        clients = [self.signed_in(self.s) for _ in range(2)]
        pages = [c.get(self.link) for c in clients]
        barrier = Barrier(2)

        def race(i):
            try:
                barrier.wait(timeout=10)
                return self.send("close", user=clients[i], page=pages[i], confirm="yes").status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(race, (0,1))), [302, 409])
        self.assertEqual(self.send("reopen", note="New review").status_code, 302)
        self.peer.delete()
        self.assertEqual(self.send("close", confirm="yes").status_code, 409)
        self.assertEqual(self.r.get(self.link).status_code, 403)

    def test_prior_correction_and_unrelated_findings(self):
        self.verify()
        april = self.close()
        self.assertEqual(save(self.c, MAY).status_code, 302)
        self.match(MATCH.replace(b"04-30", b"05-31").replace(b"04-01", b"05-01").replace(
            b"G95000425", b"G95000525").replace(b"189000", b"195800").replace(
            b"15120", b"15664").replace(b"204120", b"211464"))
        self.verify()
        may = self.close()
        self.assertContains(self.c.get(may.url), "higher than in April")
        self.match(OPEN, april.source_url)
        self.assertFalse(self.c.get(self.link).context["row"].closed)
        updated = self.c.get(may.url).context["row"]
        self.assertTrue(updated.verified)
        self.assertFalse(updated.closed)
        self.assertEqual(updated.state, "Prior invoice open")
        self.assertEqual(self.send("close", path=may.url, confirm="yes").status_code, 409)
        self.assertEqual(self.send("close", confirm="yes").status_code, 409)

    def test_tax_correction_is_distinct_from_spending(self):
        self.verify()
        original = self.close()
        self.match(MATCH.replace(b"15120", b"15245").replace(b"204120", b"204245"), original.source_url)
        expected = "Invoice tax rose by 125 USD. Pretax charges were unchanged."
        self.assertContains(self.c.get("/desk/"), expected)
        self.assertContains(self.c.get(self.link.replace("/desk/", "/desk/year/")), expected)

    def test_equal_total_different_rows_return_the_close(self):
        self.verify()
        first = self.close()
        revised = AZ.replace(b",5500,", b",5499,", 1).replace(b",5500,", b",5501,", 1)
        self.assertEqual(save(self.c, revised, corrected="yes").status_code, 302)
        row = self.c.get("/desk/").context["months"][0]
        self.assertEqual(row.summary["total"], "189000")
        self.assertFalse(row.closed or row.verified)
        self.assertEqual(row.check.status, "reopened")
        self.assertEqual(self.c.get(first.url).url, row.url)
        self.match(MATCH)
        self.assertEqual(self.send("close", confirm="yes").status_code, 409)

    def test_archive_scope_stale_selection_and_storage_failure(self):
        from io import BytesIO
        import json
        from zipfile import ZipFile

        path = "/desk/records/"
        stale = self.c.get(path)
        self.verify()
        month = self.close()
        self.assertEqual(self.send("download", path=path, page=stale, confirm="yes").status_code, 409)
        self.assertEqual(self.r.get(path).status_code, 403)
        other = self.signed_in(self.owner("Outside"))
        self.assertEqual(self.send("download", path=path, page=self.c.get(path), user=other, confirm="yes").status_code, 409)
        with patch("enterprise.monthly_records.MAX_BYTES", 10):
            self.assertEqual(self.send("download", path=path, confirm="yes").status_code, 503)
        with patch("enterprise.monthly_records.write_bundle", side_effect=OSError("private directory")):
            response = self.send("download", path=path, confirm="yes")
            self.assertNotContains(response, "private directory", status_code=503)
        result = self.send("download", path=path, confirm="yes")
        self.assertIn("no-store", result["Cache-Control"])
        with ZipFile(BytesIO(b"".join(result.streaming_content))) as z:
            manifest = json.loads(z.read("manifest.json"))
            self.assertEqual(manifest["workspace"], self.s.workspace_id)
            content_size = sum(f["bytes"] for f in manifest["files"].values())
            with patch("enterprise.monthly_records.MAX_BYTES", content_size+1):
                self.assertEqual(self.send("download", path=path, confirm="yes").status_code, 503)
            self.assertContains(self.c.get("/administration/"), "Monthly evidence archive generated", count=1)
            meta = json.loads(z.read(f"issues/{month.issue.pk}.json"))
            self.assertEqual((meta["number"], meta["provider"]), (1, month.issue.provider))
            for name, info in manifest["files"].items():
                self.assertEqual(sha256(z.read(name)).hexdigest(), info["sha256"])
            self.assertEqual(len(z.read(f"reviews/{month.pk}/rows.jsonl").splitlines()), 90)
            self.assertEqual(json.loads(z.read("findings.jsonl"))["actor"], self.peer.pk)
            self.assertEqual(json.loads(z.read("decisions.jsonl"))["detail"]["identifier"], month.issue.identifier)
            self.assertEqual(z.read(f"issues/{month.issue.pk}.txt"), self.c.get(month.issue.url + "?download=1").content)

    def test_close_view_keeps_incompatible_identity_warning(self):
        self.assertEqual(save(self.c, MAY.replace(b"BP-444", b"BP-4444")).status_code,302)
        url = self.c.get("/desk/").context["months"][0].url
        self.assertContains(self.c.get(url), "Comparison held")
        self.assertNotContains(self.c.get(url), "+6,500 USD")
        self.assertIsNone(self.c.get(url).context["row"].prior)
        self.assertNotIn("change", self.c.get(url).context["story"]["lookup"])
