from datetime import timedelta
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from pilot import finance, store
from .governance import USER_SCHEMA, may_export, sync_reviewer
from .models import Invitation, Membership, Workspace
from .test_ops import Rehearsal


class Governance(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("Origin")
        self.other = self.owner("Separate")
        self.owner_client = self.signed_in(self.seat)
        self.password = str(uuid4())
        self.user = User.objects.create_user("local@sample.test", password=self.password)
        self.reader = Membership.objects.create(user=self.user, workspace=self.seat.workspace, role="reviewer")
        self.reader_client = self.signed_in(self.reader)
        self.workspace = self.seat.workspace_id
        self.data = finance.parse(b"date,provider,amount,currency\n2025-01-02,Pine,1.000000000001,USD", "csv")
        self.revision = store.save(self.seat, 0, self.data)

    def test_export_permission_checked_again_on_every_download(self):
        path = self.reader_client.get("/").context["brief_url"]
        paths = [path, f"/period/{self.revision.pk}/brief/", self.reader_client.get("/").context["report_url"]]
        fields = dict(workspace=self.workspace, membership=self.reader.pk, action="block")
        self.assertEqual(self.reader_client.post("/governance/", fields).status_code, 403)
        self.assertEqual(self.owner_client.post("/governance/", fields | {"workspace": 0}).status_code, 403)
        self.assertEqual(self.owner_client.post("/governance/", fields | {"membership": self.other.pk}).status_code, 404)
        fields["token"] = self.owner_client.get("/governance/").context["permission_token"]
        self.assertEqual(self.owner_client.post("/governance/", fields).status_code, 302)
        self.assertFalse(may_export(self.reader))
        self.assertContains(self.reader_client.get("/"), "Pine")
        for url in paths:
            self.assertEqual(self.reader_client.get(url).status_code, 403)
            self.assertEqual(self.owner_client.get(url).status_code, 200)
        fields["token"] = self.owner_client.get("/governance/").context["permission_token"]
        self.owner_client.post("/governance/", fields | {"action": "allow"})
        for url in paths:
            self.assertEqual(self.reader_client.get(url).status_code, 200)

    def test_governance_rejects_stale_permission_across_admin_surfaces(self):
        c = self.owner_client
        fields = dict(workspace=self.workspace, membership=self.reader.pk, action="block")
        self.assertEqual(c.post("/governance/", fields).status_code, 409)
        token = c.get("/governance/").context["permission_token"]
        self.assertEqual(c.post("/governance/", dict(fields, token=[token, token])).status_code, 403)
        for action in ("block", "allow"):
            current = c.get("/administration/").context["token"]
            change = dict(token=current, seat=self.reader.pk, confirm="yes", action=action)
            self.assertEqual(c.post("/administration/", change).status_code, 302)
        self.assertContains(c.post("/governance/", dict(fields, token=token)),
                            "Review access again", status_code=409)
        self.assertTrue(may_export(self.reader))

    def test_portable_data_is_scoped_and_current(self):
        store.save(self.other, 0, finance.parse(b"date,provider,amount,currency\n2025-01-02,Bay,1,EUR", "csv"))
        path = f"/governance/records/?workspace={self.workspace}&generation=1"
        self.assertEqual(self.reader_client.get(path).status_code, 403)
        self.assertEqual(self.signed_in(self.other).get(path).status_code, 403)
        reply = self.owner_client.get(path)
        self.assertIn("no-store", reply["Cache-Control"])
        self.assertIn("attachment", reply["Content-Disposition"])
        self.assertNotContains(reply, "Bay")
        self.assertNotContains(reply, self.user.username)
        self.assertEqual([p["evidence"] for p in reply.json()["periods"]], [self.data])
        store.save(self.seat, 1, finance.parse(b"date,provider,amount,currency\n2025-01-02,Pine,2,USD", "csv"))
        self.assertEqual(self.owner_client.get(path).status_code, 409)

    def test_retention_is_a_reminder(self):
        fields = dict(workspace=self.workspace, action="review", days=30)
        self.assertEqual(self.owner_client.post("/governance/", fields | {"days": -1}).status_code, 403)
        self.assertEqual(self.owner_client.post("/governance/", fields).status_code, 302)
        row = Workspace.objects.get(pk=self.workspace)
        self.assertEqual(row.review_due, timezone.now().date() + timedelta(days=30))
        Workspace.objects.filter(pk=row.pk).update(review_due=timezone.now().date())
        self.assertContains(self.owner_client.get("/governance/"), "Review due since")
        self.owner_client.post("/governance/", fields | {"days": 0})
        self.assertContains(self.owner_client.get("/governance/"), "No review date")
        self.assertEqual(store.history(self.seat), [self.revision])

    def test_owner_transfer_required_and_sessions_revoked(self):
        fields = {"confirm": "yes", "password": self.password}
        self.assertEqual(self.owner_client.post("/closure/", fields).status_code, 403)
        self.assertEqual(self.reader_client.post("/closure/", fields | {"password": ""}).status_code, 422)
        second = self.signed_in(self.reader)
        Invitation.objects.create(workspace=self.other.workspace, email=self.user.username, token="invite")
        self.assertEqual(self.reader_client.post("/closure/", fields).status_code, 302)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active or self.user.has_usable_password())
        self.assertFalse(Membership.objects.filter(user=self.user).exists())
        self.assertFalse(Invitation.objects.filter(email=self.user.username).exists())
        self.assertEqual(second.get("/").status_code, 302)
        self.assertEqual(store.history(self.seat), [self.revision])

    def test_directory_fixture_scoped_and_idempotent(self):
        fixture = dict(schemas=[USER_SCHEMA], id=str(uuid4()), userName=self.user.username, active=True)
        with self.assertRaises(PermissionDenied):
            sync_reviewer(self.seat, self.user, fixture)  # Cannot take over a manually managed seat.
        with self.assertRaises(PermissionDenied):
            sync_reviewer(self.reader, self.user, fixture)
        with self.assertRaises(ValueError):
            sync_reviewer(self.other, self.user, fixture | {"active": "true"})
        for _ in range(2):
            sync_reviewer(self.other, self.user, fixture)
        member = Membership.objects.get(user=self.user, workspace=self.other.workspace)
        client = self.signed_in(member)
        self.assertFalse(may_export(member))
        with self.assertRaises(PermissionDenied):
            sync_reviewer(self.other, self.user, fixture | {"active": False, "id": str(uuid4())})
        for _ in range(2):
            sync_reviewer(self.other, self.user, fixture | {"active": False})
        self.assertEqual(client.get("/").status_code, 403)
        self.assertEqual(self.reader_client.get("/").status_code, 200)

    def test_directory_seat_cannot_own(self):
        self.reader.directory_id = uuid4()
        self.reader.save()
        self.assertContains(self.owner_client.get("/team/"), "cannot take ownership")
        response = self.owner_client.post("/team/", dict(action="transfer", workspace=self.workspace,
                                                         membership=self.reader.pk, confirm="yes"))
        self.assertEqual(response.status_code, 403)
        self.reader.refresh_from_db()
        self.assertEqual(self.reader.role, "reviewer")


    def test_printable_is_anonymous_exact_and_bound_to_the_reviewed_pair(self):
        second = finance.parse(b"date,provider,amount,currency\n2025-01-09,Pine,2,USD", "csv")
        later = store.save(self.seat, 1, second)
        url = self.owner_client.get("/").context["report_url"]
        page = self.reader_client.get(url)
        self.assertContains(page, "+0.999999999999")
        self.assertContains(page, "Provider 1")
        for hidden in ("Pine", "Origin", "local@sample.test"):
            self.assertNotContains(page, hidden)
        self.assertEqual(page.context["audit_text"],
                         self.reader_client.get(page.context["download"]).content.decode())
        store.save(self.other, 0, self.data)
        self.assertEqual(self.signed_in(self.other).get(url).status_code, 409)
        self.assertEqual(self.reader_client.get(url + "&revisions=1").status_code, 409)
        self.assertEqual(self.reader_client.post(url).status_code, 405)
        self.assertEqual(self.reader_client.get(f"/report/?revisions={later.pk}").status_code, 200)
        store.erase(self.seat, 2)
        self.assertEqual(self.reader_client.get(url).status_code, 404)
