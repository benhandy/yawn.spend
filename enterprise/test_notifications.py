"""Transactional receipt safety, with real business locks and policy scopes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import connections, transaction

from pilot import store
from . import notifications as copies, watch
from .models import DeliveryBox, Membership
from .test_ingest import SourceFixture
from .watch_input import sample_rows


class Receipts(SourceFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(self.settings(STAGE_REHEARSAL=True))
        copies.change(self.a, "enable", "new", self.now)
        rows = sample_rows(self.policy, self.now.date())
        self.warning = watch.change(self.a, self.budget["version"], "import", {"rows": rows}, now=self.now)
        self.assertTrue(self.warning["notice"])

    @transaction.atomic
    def box(self):
        store._workspace(self.a)
        return copies.read(self.a)

    def test_atomic_restart_and_concurrent_delivery(self):
        with self.assertRaises(RuntimeError), patch.object(copies.ops, "audit", side_effect=RuntimeError):
            copies.tick(self.a, now=self.now)
        self.assertEqual(self.box().pending, self.warning["version"])

        def attempt(_):
            try:
                return copies.tick(self.a, now=self.now)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(attempt, range(2))), 1)
        self.assertFalse(copies.tick(self.a, now=self.now))
        history = self.box().history
        self.assertEqual(history[0]["status"], "Local copy saved")
        self.assertNotIn(self.policy["scope"], str(history))
        self.assertNotIn("87500", str(history))

    def test_quarantine_manual_retry_and_stale_preferences(self):
        pause = settings.STATE / "mail.paused"
        pause.touch()
        for minute in (0, 1, 3):
            at = self.now + timedelta(minutes=minute)
            self.assertTrue(copies.tick(self.a, now=at))
            self.assertFalse(copies.tick(self.a, now=at))
        failed = self.box()
        self.assertEqual(failed.failures, 3)
        self.assertIsNone(failed.due)
        pause.unlink()
        copies.change(self.a, "retry", str(failed.version), at)
        with self.assertRaises(store.Conflict):
            copies.change(self.a, "disable", str(failed.version), at)
        self.assertTrue(copies.tick(self.a, now=at))
        self.assertFalse(self.box().pending)

    def test_revocation_and_row_policies(self):
        reviewer = Membership.objects.create(workspace=self.a.workspace, role="reviewer", user=self.b.user)
        for member in (self.b, reviewer):
            with transaction.atomic():
                store._workspace(member)
                self.assertFalse(DeliveryBox.objects.exists())
        with self.assertRaises(PermissionDenied):
            copies.tick(reviewer, now=self.now)
        self.a.user.is_active = False
        self.a.user.save()
        with self.assertRaises(PermissionDenied):
            copies.tick(self.a, now=self.now)

    def test_pause_or_disable_suppresses_pending(self):
        watch.change(self.a, self.warning["version"], "pause", {}, now=self.now)
        self.assertIsNone(self.box().pending)
        self.assertFalse(copies.tick(self.a, now=self.now))
        copies.change(self.a, "disable", str(self.box().version), self.now)
        self.assertFalse(self.box().enabled)

    def test_invitations_require_a_reachable_fixture(self):
        from .models import Invitation
        client = self.signed_in(self.a)
        with self.settings(MANAGED_IDENTITY=True):
            def invite(email):
                return client.post("/team/", dict(action="invite", workspace=self.a.workspace_id, email=email))
            from django.contrib.auth.models import User
            from .accounts import retired_username
            User.objects.create_user(retired_username("owner@other.test"), is_active=False)
            User.objects.create_user("new@studio.test", is_active=False)
            invite("owner@other.test")
            invite("new@studio.test")
            invite("absent@studio.test")
            self.assertFalse(Invitation.objects.exists())
            self.assertEqual(invite("reviewer@orbit.test").status_code, 302)
            self.assertEqual(Invitation.objects.get().email, "reviewer@orbit.test")

    def test_new_notice_replaces_failed_delivery_and_keeps_the_reason(self):
        pause = settings.STATE / "mail.paused"
        pause.touch()
        copies.tick(self.a, now=self.now)
        rows = [list(row) for row in self.warning["rows"]]
        rows[-1][1] = "110000"
        at = self.now + timedelta(seconds=5)
        new = watch.change(self.a, self.warning["version"], "import",
                           dict(rows=rows, corrected=True), now=at)
        self.assertTrue(new["notice"])
        self.assertEqual(self.box().pending, new["version"])
        self.assertEqual(self.box().history[1]["status"], "Superseded by a newer warning")
        pause.unlink()
        self.assertTrue(copies.tick(self.a, now=at))
        self.assertFalse(copies.tick(self.a, now=at + timedelta(minutes=2)))
        self.assertEqual(self.box().history[0]["revision"], new["version"])
