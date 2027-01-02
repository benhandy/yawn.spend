"""Integration tests for the local identity adapter and team transitions."""

from datetime import timedelta
from urllib.parse import urlsplit

from django.contrib.auth.models import User
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from .models import Invitation, Membership, Workspace


@override_settings(ROOT_URLCONF="enterprise.accounts")
class Accounts(TestCase):
    email = "finance@studio.test"
    password = "Pencil!Radio$Mirror47"

    def account(self, email):
        return User.objects.create_user(email, email, self.password)

    def link(self):
        return urlsplit(mail.outbox[-1].body.strip().splitlines()[-1]).path

    def test_registration_recovery_and_session_revocation(self):
        self.assertContains(self.client.post("/signup/", {"email": "person@example.com"}),
                            "ending in .test")
        self.client.post("/signup/", {"email": self.email})
        self.assertFalse(User.objects.exists())
        link = self.link()
        fields = {"new_password1": self.password, "new_password2": self.password}
        self.assertRedirects(self.client.post(link, fields), "/choose/")
        other = Client()
        other.force_login(User.objects.get())
        self.client.post("/password/", dict(old_password=self.password,
                                              **{k: v + "a" for k, v in fields.items()}))
        self.assertEqual(other.get("/choose/").status_code, 302)
        self.assertEqual(self.client.get("/choose/").status_code, 200)
        other.post(link, fields)
        self.assertEqual(other.get("/choose/").status_code, 302)
        other.post("/reset/", {"email": self.email})
        reset = other.get(self.link()).url
        other.post(reset, fields)
        self.assertEqual(self.client.get("/choose/").status_code, 302)
        self.assertTrue(User.objects.get().check_password(self.password))

    def test_membership_and_transfer(self):
        owner = self.account("owner@studio.test")
        self.client.force_login(owner)
        self.client.post("/choose/", {"action": "create", "name": "Studio"})
        workspace = Workspace.objects.get()
        reviewer = self.account(self.email)
        second = Client()
        second.force_login(reviewer)
        self.assertEqual(second.post("/choose/", {"action": "open",
                                                 "membership": Membership.objects.get().pk}).status_code, 404)
        invite = {"workspace": workspace.pk, "action": "invite", "email": self.email}
        self.assertRedirects(self.client.post("/team/", invite), "/team/")
        join = {"action": "join", "token": Invitation.objects.get().token}
        self.assertEqual(self.client.post("/choose/", join).status_code, 404)
        self.assertEqual(second.post("/choose/", join).status_code, 302)
        self.assertEqual(second.post("/choose/", join).status_code, 404)
        self.assertEqual(second.post("/team/", invite).status_code, 404)
        change = {"action": "transfer", "workspace": workspace.pk,
                  "membership": Membership.objects.get(user=reviewer).pk}
        self.assertEqual(self.client.post("/team/", change).status_code, 403)
        self.client.post("/team/", dict(change, confirm="yes"))
        self.assertEqual(Membership.objects.get(user=reviewer).role, "owner")
        self.assertEqual(self.client.get("/team/").status_code, 404)
        second.post("/team/", dict(change, action="remove", membership=Membership.objects.get(user=owner).pk))
        self.assertFalse(Membership.objects.filter(user=owner).exists())

    def test_expired_invitation_and_switched_workspace(self):
        owner = self.account("owner@studio.test")
        self.client.force_login(owner)
        self.client.post("/choose/", {"action": "create", "name": "One"})
        workspace = Workspace.objects.get()
        invite = {"workspace": workspace.pk, "action": "invite", "email": self.email}
        self.client.post("/team/", invite)
        self.client.post("/choose/", {"action": "create", "name": "Two"})
        self.assertEqual(self.client.post("/team/", invite).status_code, 403)
        Invitation.objects.update(created=timezone.now() - timedelta(days=8))
        self.client.force_login(self.account(self.email))
        join = {"action": "join", "token": Invitation.objects.get().token}
        self.assertEqual(self.client.post("/choose/", join).status_code, 404)

    @override_settings(ENROLLMENT="invited")
    def test_invitation_checked_again_when_registering(self):
        workspace = Workspace.objects.create(name="Studio")
        self.assertNotContains(self.client.get("/signup/"), 'id="sample-address"')
        self.client.post("/signup/", {"action": "sample"})
        self.assertNotIn("sample_token", self.client.session)
        self.client.post("/signup/", {"email": self.email})
        self.assertFalse(mail.outbox)
        first = Invitation.objects.create(workspace=workspace, email=self.email, token="one")
        self.client.post("/signup/", {"email": self.email})
        old = self.link()
        first.delete()
        Invitation.objects.create(workspace=workspace, email=self.email, token="two")
        fields = {"new_password1": self.password, "new_password2": self.password}
        self.assertRedirects(self.client.post(old, fields), "/signup/")
        self.assertFalse(User.objects.exists())
        self.client.post("/signup/", {"email": self.email})
        self.assertRedirects(self.client.post(self.link(), fields), "/choose/")
        self.assertFalse(Membership.objects.exists())

    def test_close_or_restrict_while_link_outstanding(self):
        self.client.post("/signup/", {"email": self.email})
        link = self.link()
        fields = {"new_password1": self.password, "new_password2": self.password}
        for policy in ("invited", "closed"):
            with self.settings(ENROLLMENT=policy):
                self.assertEqual(self.client.post(link, fields).url, "/signup/")
                self.assertFalse(User.objects.exists())
        with self.settings(ENROLLMENT="closed"):
            self.assertEqual(self.client.post("/signup/", {"action": "sample"}).status_code, 503)

    def test_capacity_changes_while_verification_pending(self):
        import os
        from unittest.mock import patch

        with patch.dict(os.environ, YAWN_FREE_ACCOUNTS="1"):
            self.client.post("/signup/", {"email": self.email})
            link = self.link()
            self.account("other@studio.test")
            fields = {"new_password1": self.password, "new_password2": self.password}
            self.assertEqual(self.client.post(link, fields).status_code, 503)
            self.assertEqual(User.objects.count(), 1)
            self.assertEqual(self.client.get("/signup/").status_code, 503)
            self.client.post("/reset/", {"email": "other@studio.test"})
            self.assertIn("/reset/", self.link())
