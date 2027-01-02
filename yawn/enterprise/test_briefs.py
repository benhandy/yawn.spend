"""Evidence, independent findings, issuance, supersession and scoped access."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connections
from django.utils import timezone

from pilot import store
from .models import Membership
from .test_full import URL, ROOT, MAY, FIX, post, save
from .test_ops import Rehearsal

MATCH = (ROOT / "multi95/example/azure.json").read_bytes()
OPEN = MATCH.replace(b"189000", b"196240").replace(b"15120", b"15699.2").replace(b"204120", b"211939.2")


class ReportIssues(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("Elm")
        self.c = self.signed_in(self.seat)
        self.assertEqual(save(self.c).status_code, 302)

    def invoice(self, raw):
        page = post(self.c, self.c.get(self.april), "invoice", raw)
        saved = post(self.c, page, "match", corrected="yes", confirm="yes")
        self.assertEqual(saved.status_code, 302)
        self.april = saved.url

    def test_changed_comparison_reissued_without_rewriting_original(self):
        c = self.c
        self.april = URL
        self.invoice(OPEN)
        may = save(c, MAY).url
        page = c.get(may)
        draft = post(c, page, "export")
        self.assertContains(draft, "DRAFT")
        link = post(c, page, "issue").url
        self.assertEqual(post(c, page, "issue").status_code, 409)
        first = c.get(link + "?download=1")
        self.assertContains(first, "7,240 USD")
        self.assertContains(first, "186,500 USD")
        self.assertContains(first, "+6,500 USD")
        self.assertContains(first, "Prior invoice SHA-256")
        saved = c.get(may)
        self.invoice(MATCH)
        self.assertContains(c.get(self.april), "May issue 1")
        self.assertContains(c.get("/desk/"), "Comparison revised")
        self.assertEqual(post(c, saved, "issue").status_code, 409)
        current = c.get(may)
        self.assertContains(current, "May amounts are unchanged")
        self.assertContains(current, "Reissue May brief")
        self.assertContains(current, "196,240")
        self.assertContains(current, "189,000")
        self.assertNotEqual(post(c, current, "export")["Content-Disposition"], draft["Content-Disposition"])
        revised = post(c, current, "issue").url
        self.assertContains(c.get(link), "Superseded")
        self.assertContains(c.get(revised), "Supersedes")
        subsequent = c.get(revised + "?download=1")
        self.assertNotEqual(first["Content-Disposition"], subsequent["Content-Disposition"])
        self.assertContains(subsequent, "Issue 2")
        self.assertContains(subsequent, "Difference cleared arithmetically")
        self.assertContains(subsequent, "186,500 USD")
        self.assertContains(subsequent, "+6,500 USD")
        self.assertEqual(c.get(link + "?download=1").content, first.content)
        self.assertNotContains(c.get("/desk/"), "Comparison revised")
        self.assertEqual(post(c, c.get(may), "issue").status_code, 409)

    def test_disputed_bill_prioritizes_the_open_case_over_reissue(self):
        self.april = URL
        self.invoice(OPEN)
        self.assertEqual(post(self.c, self.c.get(self.april), "issue").status_code, 302)
        pk = self.c.get(self.april).context["selected"].pk
        path = f"/cases/?review={pk}"
        response = self.c.post(path, dict(action="create", topic="invoice",
            token=self.c.get(path).context["token"], question="Which charges explain the gap?",
            assignee=self.seat.pk, due=timezone.now().date()+timedelta(days=1)))
        self.assertEqual(response.status_code, 302)
        current = self.c.get(self.april)
        self.assertContains(current, f'class="primary" href="{path}">Review open cases →')
        self.assertContains(current, "Reissue April brief")
        self.assertContains(self.c.get(f"/desk/{pk}/"), "Awaiting invoice agreement")

    def test_permissions_tenant_retention_and_reviewer_basis(self):
        c = self.c
        peer = Membership.objects.create(workspace=self.seat.workspace, role="reviewer",
                                         user=User.objects.create_user("Peer"), can_export=False)
        r = self.signed_in(peer)
        self.assertEqual(post(r, r.get(URL), "issue").status_code, 403)
        url = "/cases/?review=" + str(c.get(URL).context["selected"].pk)
        req = c.get(url)
        case = c.post(url, dict(action="create", topic="ai", token=req.context["token"],
                     question="Are the rows complete?", assignee=peer.pk, respond="yes",
                     due=timezone.now().date() + timedelta(days=1))).url
        link = post(c, c.get(URL), "issue").url
        stale = c.get(URL)
        self.assertEqual(r.get(link).status_code, 403)
        self.assertEqual(r.get(link + "?download=1").status_code, 403)
        peer.can_export = True
        peer.save()
        self.assertEqual(r.get(link + "?download=1").status_code, 200)
        other = self.signed_in(self.owner("Another team"))
        self.assertEqual(other.get(link).status_code, 404)
        response = r.post(case, dict(token=r.get(case).context["token"], action="respond",
                          finding="verified", confirm="yes", note="Checked every charge."))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(post(c, stale, "export").status_code, 409)
        self.assertContains(c.get("/desk/"), "Findings changed")
        edition = post(c, c.get(URL), "issue").url
        self.assertContains(c.get(edition), "Figures verified")
        self.assertNotContains(c.get(edition), "Checked every charge.")
        self.assertNotContains(c.get(link), "Figures verified")
        self.seat.workspace.refresh_from_db()
        store.erase(self.seat, self.seat.workspace.generation)
        self.assertEqual(c.get(link).status_code, 404)
        self.assertEqual(c.get(edition).status_code, 404)

    def test_simultaneous_issues_and_interrupted_write(self):
        c = self.c
        with self.assertRaises(RuntimeError), patch("enterprise.briefs.ops.audit", side_effect=RuntimeError):
            post(c, c.get(URL), "issue")
        self.assertFalse(c.get(URL).context["last_issue"])
        clients = [self.signed_in(self.seat) for _ in range(2)]
        pages = [client.get(URL) for client in clients]
        gate = Barrier(2)

        def submit(i):
            try:
                gate.wait(timeout=10)
                return post(clients[i], pages[i], "issue").status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(submit, (0, 1))), [302, 409])
        self.assertEqual(c.get(URL).context["last_issue"].number, 1)

    def test_charge_correction_and_missing_comparison(self):
        c = self.c
        link = post(c, c.get(URL), "issue").url
        self.assertEqual(save(c, FIX, corrected="yes").status_code, 302)
        self.assertContains(c.get("/desk/"), "Source revised")
        new = post(c, c.get(URL), "issue").url
        self.assertContains(c.get(new), "180000 → 180100 USD")
        self.assertNotContains(c.get(link), "180100")

    def test_workspace_erasure_cannot_repeat_identifier(self):
        c = self.c
        def issue():
            link = post(c, c.get(URL), "issue").url
            return c.get(link + "?download=1")["Content-Disposition"]
        first = issue()
        self.seat.workspace.refresh_from_db()
        store.erase(self.seat, self.seat.workspace.generation)
        self.assertEqual(save(c).status_code, 302)
        self.assertNotEqual(first, issue())

    def test_planning_change_is_separate(self):
        c = self.c
        link = post(c, c.get(URL), "issue").url
        old = c.get(link + "?download=1").content
        with patch("enterprise.month_context.note", return_value="Revised separate budget"):
            self.assertContains(c.get("/desk/"), "Separate plan changed")
            self.assertContains(c.get(link), "Separate plan changed")
            self.assertContains(c.get(URL), "separate planning appendix changed")
            self.assertEqual(old, c.get(link + "?download=1").content)

    def test_directional_invoice_changes_keep_tax_separate(self):
        from .briefs import invoice_delta, change_lines
        from .templatetags.ledger import usd_amount
        self.assertEqual(usd_amount("211939.2"), "211,939.20")
        self.assertEqual(usd_amount("0.000000000001"), "0.000000000001")
        a = dict(invoice="original", gap="2400", payable="261792", month="2025-04-01", revision=1,
                 id=1, digest="d", before="242400", total="240000", ai="240000", tax="19392")
        b = dict(a, gap="600", before="240600", tax="19248", payable="259848", revision=2, id=2)
        changes = " ".join(change_lines(a, b))
        self.assertIn("narrowed by 1,800 USD", changes)
        self.assertIn("including tax · -1,944 USD", changes)
        delta = invoice_delta(b, dict(b, gap="-600", payable="258552"))
        self.assertEqual((delta["reduction"], delta["gross"]), ("0", "-1296"))
