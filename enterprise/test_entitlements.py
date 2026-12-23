import os
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase
from django.utils import timezone

from pilot import finance
from . import entitlements, jobs
from .models import Audit, Invitation, Membership, Workspace


@patch.dict(os.environ, YAWN_FREE_WORKSPACES="1", YAWN_FREE_REVIEWERS="1", YAWN_FREE_IMPORTS="1")
class Limits(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("owner@team.test")
        self.business = Workspace.objects.create(name="Summer")
        self.owner = Membership.objects.create(workspace=self.business, user=self.user, role="owner")

    def test_pending_reservation(self):
        self.assertTrue(entitlements.owner_limit(self.user))
        invite = Invitation.objects.create(workspace=self.business, email="member@team.test", token="one")
        self.assertIsNone(entitlements.seat_limit(self.business, invite.email))
        self.assertTrue(entitlements.seat_limit(self.business, "another@team.test"))
        Invitation.objects.filter(pk=invite.pk).update(created=timezone.now()-timedelta(days=8))
        self.assertIsNone(entitlements.seat_limit(self.business, "another@team.test"))

    def test_one_reservation_per_job(self):
        identifier = str(uuid4())
        job = jobs.enqueue(self.owner, 0, b"charges", "csv", request_id=identifier)
        self.assertEqual(jobs.enqueue(self.owner, 0, b"charges", "csv", request_id=identifier), job)
        with self.assertRaisesMessage(finance.Hold, "monthly preview limit"):
            jobs.enqueue(self.owner, 0, b"charges", "csv")
        self.assertIsNone(entitlements.import_limit(Workspace.objects.create(name="Other")))
        Audit.objects.filter(workspace=self.business).update(created=timezone.now()-timedelta(days=32))
        self.assertIsNone(entitlements.import_limit(self.business))

    @patch.dict(os.environ, YAWN_FREE_IMPORTS="0")
    def test_bad_limit(self):
        with self.assertRaises(ImproperlyConfigured):
            entitlements.import_limit(self.business)
