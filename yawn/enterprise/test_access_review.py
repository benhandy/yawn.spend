from datetime import timedelta

from django.contrib.auth.models import User
from django.utils import timezone

from pilot import finance, store
from .models import Audit, Invitation, Membership
from .test_ops import Rehearsal


class AccessReview(Rehearsal):
    def setUp(self):
        super().setUp()
        self.member = self.owner("Studio")
        self.workspace = self.member.workspace
        self.reader = Membership.objects.create(workspace=self.workspace, role="reviewer",
                                                user=User.objects.create_user("reader@studio.test"))
        self.client = self.signed_in(self.member)
        self.download = f"/access/export/?workspace={self.workspace.pk}"

    def test_monthly_evidence_without_spending_periods_is_visible_before_deletion(self):
        from .test_full import URL, post, save

        self.reader.delete()
        c = self.client
        self.assertEqual(save(c).status_code, 302)
        self.assertEqual(post(c, c.get(URL), "issue").status_code, 302)
        close = c.get("/workspace/close/")
        for page in (c.get("/access/"), close):
            self.assertContains(page, "1 monthly cost revision")
            self.assertContains(page, "1 issued brief")
            self.assertContains(page, "0 Spending periods")
            self.assertContains(page, 'href="/desk/records/"')
            self.assertNotContains(page, "No reviewer seats")
        retry = c.post("/workspace/close/", dict(token=close.context["token"]))
        self.assertContains(retry, "1 issued brief", status_code=422)
        self.assertNotContains(c.get("/delete/"), "No saved bills")
        self.assertContains(c.get("/governance/"), "Download Spending records")
        self.assertContains(c.get("/governance/"), "Download monthly records")

    def test_scoped_and_minimized(self):
        other = self.owner("Elsewhere")
        Audit.objects.create(workspace=other.workspace, action="reviewer.removed")
        for workspace in (other.workspace, self.workspace):
            Invitation.objects.create(workspace=workspace, email="join@studio.test", token=str(workspace.pk))
        expired = Invitation.objects.create(workspace=self.workspace, email="expired@studio.test",
                                            token="expired")
        Invitation.objects.filter(pk=expired.pk).update(created=timezone.now() - timedelta(days=8))
        data = finance.parse(b"date,provider,amount,currency\n2025-01-01,Orchid,130.55,USD\n", "csv")
        store.save(self.member, 0, data)
        Audit.objects.create(workspace=self.workspace, action="Deletion receipt private-reference")
        self.assertContains(self.client.get("/access/"), self.download)
        response = self.client.get(self.download)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("attachment", response["Content-Disposition"])
        snapshot = response.json()
        self.assertEqual(snapshot["workspace"], self.workspace.pk)
        for key in ("reviewer_seats", "pending_invitations", "saved_periods"):
            self.assertEqual(snapshot[key], 1)
        self.assertFalse(snapshot["truncated"])
        self.assertEqual([e["action"] for e in snapshot["events"]], ["redacted", "Period saved"])
        for term in ("@studio", "private-reference", "Orchid", "130.55", "Studio", "actor"):
            self.assertNotContains(response, term)
        self.assertTrue(Audit.objects.filter(workspace=self.workspace,
                                             action="access.snapshot.generated").exists())
        for path in ("/access/export/", self.download + "&workspace=1",
                     f"/access/export/?workspace={other.workspace.pk}"):
            self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.client.post(self.download).status_code, 405)

    def test_revocation_and_transfer(self):
        reader = self.signed_in(self.reader)
        for path in ("/access/", self.download):
            self.assertEqual(reader.get(path).status_code, 403)
        self.client.post("/team/", dict(action="transfer", workspace=self.workspace.pk,
                                        membership=self.reader.pk, confirm="yes"))
        self.assertEqual(reader.get(self.download).status_code, 200)
        self.assertEqual(self.client.get(self.download).status_code, 403)
        reader.post("/team/", dict(action="remove", workspace=self.workspace.pk,
                                   membership=self.member.pk))
        for path in ("/access/", self.download):
            self.assertEqual(self.client.get(path).status_code, 403)

    def test_truncation_visible(self):
        Audit.objects.bulk_create([Audit(workspace=self.workspace, action="review.read")
                                   for _ in range(51)])
        snapshot = self.client.get(self.download).json()
        self.assertTrue(snapshot["truncated"])
        self.assertEqual(len(snapshot["events"]), 50)
