"""Exercise the disposable identity and workspace controls on PostgreSQL."""
import os
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

from django.contrib.auth.models import User
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase

from pilot import finance, store
from . import retention
from .models import Audit, Invitation, Membership, Workspace
from .test_ops import Rehearsal


class LocalMailbox(TestCase):
    def test_generated_address_belongs_only_to_its_browser(self):
        second = Client()
        self.client.post("/signup/", {"action": "sample", "email": "owner@studio.test"})
        page = self.client.get("/mail/")
        address = page.context["sample"]
        link = f'/verify/{page.context["token"]}/'
        self.assertNotEqual(address, "owner@studio.test")
        self.assertContains(page, link)
        self.assertFalse(mail.outbox)
        self.assertNotContains(second.get("/mail/"), address)
        self.assertRedirects(second.get(link), "/signup/")
        password = str(uuid4())
        fields = {"new_password1": password, "new_password2": password}
        self.assertRedirects(self.client.post(link, fields), "/choose/")
        self.assertEqual(User.objects.get().email, address)
        self.assertRedirects(self.client.get(link), "/signup/")
        self.assertNotContains(self.client.get("/mail/"), link)
        self.assertFalse(Workspace.objects.exists())

    def test_typed_mail_does_not_inherit_a_sample_link(self):
        self.client.post("/signup/", {"action": "sample"})
        token = self.client.get("/mail/").context["token"]
        self.client.post("/signup/", {"email": "typed@studio.test"})
        self.assertNotContains(self.client.get("/mail/"), "/verify/")
        self.assertRedirects(self.client.get(f"/verify/{token}/"), "/signup/")
        self.assertEqual(mail.outbox[0].to, ["typed@studio.test"])
        self.client.post("/signup/", {"action": "sample"})
        self.client.post("/reset/", {"email": "typed@studio.test"})
        self.assertNotContains(self.client.get("/mail/"), "/verify/")

    def test_expired_local_link(self):
        self.client.post("/signup/", {"action": "sample"})
        with patch("django.core.signing.time.time", return_value=4_000_000_000):
            self.assertRedirects(self.client.get("/mail/"), "/signup/")

    def test_profile_export_revocation_and_retirement(self):
        address = "typed@studio.test"
        self.client.post("/signup/", {"email": address})
        link = urlsplit(mail.outbox[-1].body.strip().splitlines()[-1]).path
        password = str(uuid4())
        fields = {"new_password1": password, "new_password2": password}
        self.client.post(link, fields)
        account = User.objects.get()
        second = Client()
        second.force_login(account)
        self.assertRedirects(self.client.post("/account/", {"action": "profile", "first_name": "Lee"}),
                             "/account/")
        response = self.client.get("/account/export/")
        self.assertEqual(response.json()["display_name"], "Lee")
        self.assertNotContains(response, account.password)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.client.post("/account/", {"action": "revoke"}).status_code, 422)
        self.assertEqual(second.get("/account/").status_code, 200)
        self.assertRedirects(self.client.post("/account/", {"action": "revoke", "password": password}),
                             "/account/")
        self.assertEqual(second.get("/account/").status_code, 302)
        self.client.post("/closure/", {"password": password, "confirm": "yes"})
        account.refresh_from_db()
        self.assertFalse(account.is_active or account.email or account.first_name)
        self.assertNotIn(address, account.username)
        self.client.post(link, fields)
        self.client.post("/signup/", {"email": address})
        self.assertFalse(User.objects.filter(is_active=True).exists())
        self.assertEqual(len(mail.outbox), 1)


class WorkspaceClosure(Rehearsal):
    def setUp(self):
        super().setUp()
        retention.initialize()
        self.owner_seat = seat = self.owner("Studio")
        self.other = self.owner("Other")
        self.password = str(uuid4())
        seat.user.set_password(self.password)
        seat.user.save()
        self.client = self.signed_in(seat)
        self.reader = Membership.objects.create(
            workspace=seat.workspace, role="reviewer", user=User.objects.create_user("reader@studio.test"))
        self.reader_client = self.signed_in(self.reader)
        data = finance.parse(b"date,provider,amount,currency\n2025-01-02,Pine,1,USD", "csv")
        store.save(seat, 0, data)
        self.path = "/workspace/close/"
        self.fields = {"password": self.password, "confirm": "yes",
                       "token": self.client.get(self.path).context["token"]}

    def test_scope_and_confirmation(self):
        self.assertEqual(self.reader_client.get(self.path).status_code, 403)
        self.assertEqual(self.reader_client.post(self.path, self.fields).status_code, 403)
        self.assertEqual(self.signed_in(self.other).post(self.path, self.fields).status_code, 409)
        self.assertEqual(self.client.post(self.path, self.fields | {"confirm": "no"}).status_code, 422)
        self.assertEqual(self.client.post(self.path, self.fields | {"password": ""}).status_code, 422)
        self.assertEqual(len(store.history(self.owner_seat)), 1)

    def test_stale_form_and_confirmed_deletion(self):
        workspace = self.owner_seat.workspace
        Invitation.objects.create(workspace=workspace, email="new@studio.test", token="new")
        self.assertEqual(self.client.post(self.path, self.fields).status_code, 409)
        self.fields["token"] = self.client.get(self.path).context["token"]
        self.assertRedirects(self.client.post(self.path, self.fields), "/choose/")
        self.assertEqual(self.reader_client.get("/").status_code, 403)
        self.assertFalse(Membership.objects.filter(workspace=workspace).exists())
        self.assertFalse(Invitation.objects.filter(workspace=workspace).exists())
        workspace.refresh_from_db()
        self.assertEqual(workspace.name, "")
        self.assertTrue(Audit.objects.filter(workspace=workspace, action__startswith=retention.CLOSED).exists())
        with self.assertRaises(PermissionDenied):
            store.history(self.owner_seat)
        self.assertEqual(store.history(self.other), [])
        retention.check()

    @patch.dict(os.environ, YAWN_FREE_WORKSPACES="1", YAWN_FREE_REVIEWERS="1")
    def test_capacity_serialized_on_create_invite_and_transfer(self):
        self.assertContains(self.client.post("/choose/", {"action": "create", "name": "Extra"}),
                            "workspace limit")
        self.assertContains(self.client.post("/team/", {
            "action": "invite", "email": "extra@studio.test", "workspace": self.owner_seat.workspace_id,
        }), "reviewer places")
        self.reader_client.post("/choose/", {"action": "create", "name": "Mine"})
        self.assertContains(self.client.post("/team/", {
            "action": "transfer", "workspace": self.owner_seat.workspace_id,
            "membership": self.reader.pk, "confirm": "yes",
        }, follow=True), "maximum number")
        self.owner_seat.refresh_from_db()
        self.assertEqual(self.owner_seat.role, "owner")
