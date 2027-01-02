"""Independent response, correction and erasure through the monthly review surface."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.contrib.auth.models import User
from django.db import DatabaseError, connections, transaction
from django.utils import timezone

from pilot import store
from . import cases
from .models import CaseEvent, CaseResponse, CostReview, Membership, ReviewCase
from .test_full import AZ, MAY, ROOT, URL, post, save
from .test_ops import Rehearsal

DOC = (ROOT / "multi95/example/azure.json").read_bytes()
HIGH = DOC.replace(b'189000', b'196240').replace(b'15120', b'15699.2').replace(b'204120', b'211939.2')


class Cases(Rehearsal):
    def setUp(self):
        super().setUp()
        self.own = self.owner("Cedar")
        self.a = self.signed_in(self.own)
        self.peer = self.reviewer("Reader")
        self.b = self.signed_in(self.peer)
        self.due = str(timezone.now().date() + timedelta(days=1))
        self.assertEqual(save(self.a).status_code, 302)
        self.april = self.a.get(URL).context["selected"]

    def reviewer(self, name):
        return Membership.objects.create(workspace=self.own.workspace, role="reviewer",
                                         user=User.objects.create_user(name), can_export=False)

    def create(self, topic="invoice", *, ask=True, month=None):
        url = f"/cases/?review={(month or self.april).pk}"
        req = self.a.get(url)
        opened = self.a.post(url, dict(action="create", topic=topic, token=req.context["token"],
            question="Check the change <ledger>", assignee=self.peer.pk, due=self.due, respond="yes" if ask else ""))
        self.assertEqual(opened.status_code, 302)
        return opened.url

    def change(self, c, path, action, **kwargs):
        response = c.get(path)
        return c.post(path, dict(action=action, token=response.context["token"], **kwargs))

    def test_my_attention_matches_desk_and_response_permission(self):
        path = self.create(ask=False)

        def check(requested):
            case = self.b.get(path).context["case"]
            self.assertEqual(case.can_respond, requested)
            for client, expected in ((self.b, requested), (self.a, not requested)):
                desk = client.get("/desk/")
                self.assertEqual(desk.context["unresolved"], 1)
                self.assertEqual(desk.context["mine"], [case] if expected else [])
                listing = client.get("/cases/?show=mine")
                self.assertEqual(listing.context["items"], desk.context["mine"])
                self.assertContains(listing, f"My attention <span>{int(expected)}</span>")
                if client is self.b and not requested:
                    self.assertContains(listing, "No response requested")
                    self.assertContains(client.get("/cases/"), "Check the change")

        check(False)
        self.assertEqual(self.change(self.a, path, "clarify", respond="yes", note="Verify?").status_code, 302)
        check(True)
        self.assertEqual(self.change(self.b, path, "respond", note="Verified", finding="verified",
                                     confirm="yes").status_code, 302)
        check(False)
        self.assertEqual(self.change(self.a, path, "resolve", note="Done", confirm="yes").status_code, 302)
        self.assertEqual(self.change(self.a, path, "reopen", note="New detail").status_code, 302)
        check(False)

    def test_response_and_authority(self):
        path = self.create(ask=False)
        self.assertNotContains(self.b.get(path), "Record response")
        self.assertEqual(self.change(self.b, path, "respond", note="no", finding="verified",
                                     confirm="yes").status_code, 403)
        self.assertEqual(self.change(self.a, path, "clarify", respond="yes", note="Any adjustment?").status_code, 302)
        self.assertContains(self.b.get(path), "Record response")
        for action in ("resolve", "assign", "clarify", "comment", "reopen"):
            self.assertEqual(self.change(self.b, path, action, note="no", confirm="yes").status_code, 403)
        self.assertEqual(self.change(self.b, path, "respond", note="Need more", finding="comment",
                                     confirm="yes").status_code, 302)
        self.assertEqual(self.change(self.b, path, "respond", note="No control", finding="evidence",
                                     confirm="yes").status_code, 302)
        self.assertEqual(self.change(self.b, path, "respond", note="Retry", finding="verified",
                                     confirm="yes").status_code, 403)
        self.assertContains(self.a.get(path), "Additional evidence required")
        self.assertContains(self.a.get("/cases/?show=mine"), "Check the change")
        self.assertNotContains(self.b.get("/cases/?show=mine"), "Check the change")
        self.assertContains(self.a.get(path), "&lt;ledger&gt;")
        self.assertEqual(post(self.b, self.b.get(URL), "export").status_code, 403)
        self.assertEqual(self.change(self.a, path, "resolve", note="Closed by owner", confirm="yes").status_code, 302)
        self.assertContains(self.b.get('/cases/?show=closed'), "Check the change")
        self.assertContains(self.b.get(self.b.get(URL).context["case_url"]), "Check the change")
        self.assertEqual(self.change(self.a, path, "reopen", note="New detail").status_code, 302)
        self.assertContains(self.b.get(path), "New detail")
        self.assertNotContains(self.b.get(path), "Record response")

    def test_seat_revocation_and_tenant(self):
        path = self.create()
        self.assertEqual(self.signed_in(self.owner("Other")).get(path).status_code, 404)
        self.assertEqual(self.signed_in(self.reviewer("Unassigned")).get(path).status_code, 200)
        self.assertNotContains(self.signed_in(self.reviewer("Fourth")).get(path), "Record response")
        same_user = self.peer.user
        self.peer.delete()
        self.assertEqual(self.b.get(path).status_code, 403)
        new = Membership.objects.create(workspace=self.own.workspace, role="reviewer", user=same_user)
        self.assertNotContains(self.signed_in(new).get(path), "Record response")
        self.assertContains(self.a.get(path), "no longer active")
        self.assertEqual(self.change(self.a, path, "assign", assignee=new.pk,
                                     respond="yes", due=self.due).status_code, 302)
        self.assertContains(self.signed_in(new).get(path), "Record response")

    def test_selective_reopen(self):
        page = post(self.a, self.a.get(URL), "invoice", HIGH)
        self.assertEqual(post(self.a, page, "match", confirm="yes").status_code, 302)
        self.april = self.a.get(URL).context["selected"]
        self.assertEqual(save(self.a, MAY).status_code, 302)
        may = self.a.get(URL).context["selected"]
        april = self.create()
        change = self.create("change", month=may)
        for path in (april, change):
            self.assertEqual(self.change(self.b, path, "respond", note="Checked", finding="verified",
                                         confirm="yes").status_code, 302)
            self.assertEqual(self.change(self.a, path, "resolve", note="Held meeting", confirm="yes").status_code, 302)
        self.assertContains(self.a.get(april), "7,240 USD")
        original = self.a.get(URL + f"?review={self.april.pk}")
        correction = post(self.a, original, "invoice", DOC)
        self.assertEqual(post(self.a, correction, "match", confirm="yes", corrected="yes").status_code, 302)
        self.assertContains(self.b.get(april), "7,240 USD → 0 USD")
        self.assertEqual(self.b.get("/desk/").context["mine"], [])
        self.assertContains(self.b.get("/cases/?show=mine"), "No response requested")
        self.assertContains(self.b.get(april), "Figures verified")
        self.assertContains(self.b.get(change), "Investigation resolved")
        with transaction.atomic():
            store._workspace(self.own)
            current = cases.context(self.own, may, cases._prior(self.own, may))
            self.assertEqual(current["case_count"], 1)
            self.assertIn("Reopened", current["case_note"])
            self.assertIn("Figures verified", current["case_note"])

    def test_offsetting_adjustments_and_stale_update(self):
        path = self.create("ai")
        first = self.b.get(path).context["token"]
        self.change(self.a, path, "active", note="Review started")
        self.assertEqual(self.b.post(path, dict(token=first, action="respond", note="Old", finding="verified",
                                              confirm="yes")).status_code, 409)
        corrected = AZ.replace(b',5500,', b',5499,', 1).replace(b',5500,', b',5501,', 1)
        self.assertEqual(save(self.a, corrected, corrected="yes").status_code, 302)
        self.assertContains(self.a.get(path), "The figure is still 180,000 USD")
        self.assertNotContains(self.b.get(path), "Record response")

    def test_racing_comments_and_erasure(self):
        path = self.create()
        form = dict(token=self.a.get(path).context["token"], action="comment", note="First")
        barrier = Barrier(2)
        def send(_):
            from django.test import Client
            actor = Client()
            actor.cookies = self.a.cookies.copy()
            try:
                barrier.wait(timeout=8)
                return actor.post(path, form).status_code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(send, range(2))), [302, 409])
        self.change(self.b, path, "respond", note="Done", finding="verified", confirm="yes")
        with transaction.atomic():
            scope = store._workspace(self.own, write=True)
            self.assertEqual(CaseResponse.objects.count(), 1)
            store.erase(self.own, scope.generation)
            for model in (CaseEvent, CaseResponse, ReviewCase, CostReview):
                self.assertFalse(model.objects.exists())

    def test_wrong_case_wrong_assignment_and_explicit_consent(self):
        invoice = self.create()
        amount = self.create("total", ask=False)
        outside = self.owner("Another team")
        self.assertEqual(self.change(self.a, invoice, "assign", due=self.due,
                                     assignee=outside.pk, respond="yes").status_code, 422)
        self.assertEqual(self.change(self.a, invoice, "assign", due="2020-02-30",
                                     assignee=self.own.pk).status_code, 422)
        self.assertEqual(self.change(self.a, invoice, "resolve", note="No reply", confirm="yes").status_code, 422)
        self.assertEqual(self.change(self.b, invoice, "respond", finding="verified", note="No consent").status_code, 422)
        form = dict(token=self.b.get(invoice).context["token"], action="respond", note="Right case only",
                    confirm="yes", finding="scope")
        self.assertEqual(self.b.post(amount, form).status_code, 403)
        self.assertEqual(self.b.post(invoice, form).status_code, 302)
        self.assertEqual(self.b.post(invoice, form).status_code, 403)
        self.assertEqual(self.change(self.a, invoice, "assign", due=self.due,
                                     assignee=self.peer.pk).status_code, 302)
        self.assertEqual(self.b.get(invoice).context["case"].result.finding, "scope")
        self.assertEqual(self.change(self.a, invoice, "clarify", note="Which payer?", respond="yes").status_code, 302)
        self.assertEqual(self.b.post(invoice, form).status_code, 409)
        self.assertContains(self.b.get(invoice), "Clarification requested")
        self.assertEqual(self.change(self.b, invoice, "respond", note="Confirmed payer",
                                     finding="explained", confirm="yes").status_code, 302)
        self.assertContains(self.a.get(invoice), "Scope mismatch")
        self.assertContains(self.a.get(invoice), "Explanation received")

    def test_unrelated_charge_and_interrupted_owner_action(self):
        from unittest.mock import patch
        ai = self.create("ai")
        ledger = self.create("total")
        self.assertEqual(self.change(self.b, ai, "respond", finding="verified",
                                     note="All direct amounts match.", confirm="yes").status_code, 302)
        with patch("enterprise.cases.ops.audit", side_effect=RuntimeError("cut")):
            with self.assertRaises(RuntimeError):
                self.change(self.a, ai, "resolve", note="Must roll back", confirm="yes")
        self.assertNotContains(self.a.get(ai), "Must roll back")
        non_ai = AZ.replace(b',200,/', b',201,/', 1)
        self.assertNotEqual(non_ai, AZ)
        self.assertEqual(save(self.a, non_ai, corrected="yes").status_code, 302)
        self.assertContains(self.b.get(ledger), "Reopened after revision")
        self.assertNotContains(self.b.get(ai), "Reopened after revision")
        self.assertEqual(self.b.get(ai).context["case"].result.finding, "verified")

    def test_different_billing_identity_keeps_prior_cases_out(self):
        self.create()
        may = save(self.a, MAY.replace(b"BP-444", b"BP-445"))
        self.assertEqual(may.status_code, 302)
        page = self.a.get(may.url)
        self.assertEqual(page.context["case_count"], 0)
        self.assertNotContains(self.a.get(page.context["case_url"]), "Check the change")
        self.assertNotContains(post(self.a, page, "export"), "Invoice check · Assigned")

    def test_historical_finding_links_pin_an_intermediate_comparison(self):
        from .test_full import FIX
        self.assertEqual(save(self.a, MAY).status_code, 302)
        may = self.a.get(URL).context["selected"]
        path = self.create("change", month=may)
        edit = save(self.a, FIX, corrected="yes")
        middle = self.a.get(edit.url).context["selected"]
        case = self.b.get(path).context["case"]
        self.assertEqual(case.basis["prior"], middle.pk)
        self.assertEqual(case.basis["amount"], "+6,400 USD")
        self.assertEqual(self.change(self.a, path, "clarify", respond="yes", note="Verify April").status_code, 302)
        self.assertEqual(self.change(self.b, path, "respond", note="Checked both", finding="verified",
                                     confirm="yes").status_code, 302)
        last = save(self.a, AZ.replace(b",5500,", b",5501,", 1), corrected="yes")
        self.assertEqual(last.status_code, 302)
        current = self.b.get(path)
        self.assertNotEqual(current.context["case"].basis["prior"], middle.pk)
        proof = f"{URL}?review={may.pk}&basis={middle.pk}&ref=change&side=prior"
        self.assertContains(current, proof.replace("&", "&amp;"))
        old = self.b.get(proof)
        self.assertEqual(old.status_code, 200)
        self.assertEqual(old.context["row"].pk, middle.pk)
        self.assertContains(old, "+6,400 USD")
        self.assertTrue(old.context["historical"])

    def test_issued_only_basis_and_unrecorded_revision(self):
        self.assertEqual(save(self.a, MAY).status_code, 302)
        may = self.a.get(URL).context["selected"]
        for value in (5501, 5502, 5503):
            edit = save(self.a, AZ.replace(b",5500,", f",{value},".encode(), 1), corrected="yes")
            april = self.a.get(edit.url).context["selected"]
            path = f"{URL}?review={may.pk}&basis={april.pk}"
            if value == 5501:
                self.assertEqual(post(self.a, self.a.get(URL), "issue").status_code, 302)
                issued = path
            elif value == 5502:
                missing = path
        self.assertContains(self.a.get(issued), "Historical only")
        self.assertEqual(self.a.get(missing).status_code, 409)
        self.assertEqual(self.a.get(issued+"00000000000000000000000").status_code, 409)

    def test_database_response_scope(self):
        path = self.create()
        case = self.a.get(path).context["case"]
        other = self.reviewer("Different")
        attrs = dict(watch_id=self.own.workspace_id, case=case, actor=self.peer.pk,
                     turn=case.turn, finding="verified", note="No", basis=case.basis)
        for actor, changed in [(other, dict(actor=other.pk)), (self.peer, dict(turn=case.turn + 1)),
                               (self.peer, dict(basis={})), (self.peer, dict(actor=self.own.pk))]:
            with self.assertRaises(DatabaseError), transaction.atomic():
                store._workspace(actor)
                CaseResponse.objects.create(**{**attrs, **changed})
        self.assertFalse(self.a.get(path).context["case"].result)
