"""Real PostgreSQL and HTTP boundaries for access reviews and directory updates."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import connections, transaction
from django.test import Client
from django.utils import timezone

from pilot import store
from . import administration as admin, governance, ops
from .models import Audit, DirectoryWatermark, Invitation, Membership
from .test_ops import Rehearsal

URL = "/administration/"


class Administration(Rehearsal):
    def setUp(self):
        super().setUp()
        self.owner_seat = self.owner("Cedar")
        self.ws = self.owner_seat.workspace
        self.c = self.signed_in(self.owner_seat)
        self.other = self.owner("Elsewhere")
        self.peer = Membership.objects.create(workspace=self.ws, role="reviewer",
            user=User.objects.create_user("private@example.test"), can_export=False)
        self.reader = self.signed_in(self.peer)

    def fields(self, action, seat=None):
        return dict(action=action, seat=(seat or self.peer).pk, confirm="yes",
                    token=self.c.get(URL).context["token"])

    def test_legacy_and_regranted_owner_seats_require_reselection(self):
        session = self.c.session
        session.pop("workspace_seat")
        session.save()
        self.assertEqual(self.c.get(URL).status_code, 403)
        self.assertEqual(self.c.get("/team/").url, "/choose/")
        self.assertEqual(self.c.post("/choose/", dict(action="open", membership=self.owner_seat.pk)).status_code, 302)
        self.assertEqual(self.c.get(URL).status_code, 200)
        user = self.owner_seat.user
        self.owner_seat.delete()
        replacement = Membership.objects.create(user=user, workspace=self.ws, role="owner")
        self.assertEqual(self.c.get(URL).status_code, 403)
        self.assertEqual(self.c.get("/team/").status_code, 404)
        self.assertEqual(self.c.post("/team/", dict(action="transfer", membership=self.peer.pk,
            confirm="yes", workspace=self.ws.pk)).status_code, 404)
        self.assertTrue(Membership.objects.filter(pk=replacement.pk, role="owner").exists())
        self.c.post("/choose/", dict(action="open", membership=replacement.pk))
        self.assertEqual(self.c.get("/team/").status_code, 200)

    def test_authorization_and_seat_lifecycle(self):
        page = self.c.get(URL)
        self.assertContains(page, "Downloads blocked")
        self.assertEqual(self.reader.get(URL).status_code, 403)
        self.assertEqual(self.reader.post(URL, self.fields("allow")).status_code, 403)
        self.assertEqual(self.c.post(URL, self.fields("remove", self.other)).status_code, 403)
        self.assertEqual(self.c.post(URL, self.fields("remove", self.owner_seat)).status_code, 403)
        grant = self.fields("allow")
        stale = self.fields("review")
        self.assertEqual(self.c.post(URL, grant).status_code, 302)
        self.assertTrue(governance.may_export(self.peer))
        self.assertEqual(self.c.post(URL, stale).status_code, 409)
        self.assertEqual(self.c.post(URL, self.fields("review")).status_code, 302)
        self.assertContains(self.c.get(URL), "Review recorded")
        self.assertEqual(self.c.post(URL, self.fields("block")).status_code, 302)
        self.assertContains(self.c.get(URL), "Access has changed")
        self.assertFalse(governance.may_export(self.peer))
        self.assertEqual(self.c.post(URL, grant).status_code, 409)
        self.assertEqual(self.c.post(URL, self.fields("remove")).status_code, 302)
        self.assertEqual(self.reader.get("/cases/").status_code, 403)
        removal = Audit.objects.get(action="reviewer.removed")
        self.assertEqual((removal.actor_seat, removal.subject_seat), (self.owner_seat.pk, self.peer.pk))
        self.assertFalse(Membership.objects.filter(pk=self.peer.pk).exists())

    def test_owner_can_recertify_unchanged_roster_without_automatic_expiry(self):
        self.assertEqual(self.c.post(URL, self.fields("review")).status_code, 302)
        page = self.c.get(URL)
        self.assertContains(page, "Check again by")
        self.assertNotContains(page, "Record access review")
        with patch.object(admin, "datetime") as now:
            now.now.return_value = page.context["access_due"]
            late = self.c.get(URL)
            self.assertContains(late, "Check access again")
            self.assertContains(late, "Record access review")
            form = self.fields("review")
        self.assertEqual(self.reader.get("/cases/").status_code, 200)
        self.assertEqual(self.c.post(URL, form).status_code, 302)
        self.assertEqual(self.c.post(URL, form).status_code, 409)
        self.assertEqual(Audit.objects.filter(action="access.reviewed").count(), 2)

    def test_audit_export_is_bound_filtered_and_redacted(self):
        ops.audit(self.other, "close.closed")
        ops.audit(self.owner_seat, "Deletion receipt confidential")
        ops.audit(self.owner_seat, "cost.issued")
        ops.audit(self.peer, "case.response")
        today = str(timezone.now().date())
        query = dict(group="Investigations", seat=self.peer.pk, **{"from": today, "through": today})
        page = self.c.get(URL, query)
        self.assertContains(page, "Reviewer responded")
        self.assertNotContains(page, "Monthly brief issued")
        endpoint = URL + "export/?" + page.context["params"]
        ops.audit(self.peer, "case.response")
        response = self.c.get(endpoint)
        events = response.json()["events"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["actor"], self.peer.pk)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(self.reader.get(endpoint).status_code, 403)
        self.assertEqual(self.signed_in(self.other).get(endpoint).status_code, 403)
        exported = self.c.get(URL + "export/?" + self.c.get(URL).context["params"])
        self.assertContains(exported, "Details withheld")
        for value in ("@example", "confidential", "Cedar", "Month closed", "Elsewhere"):
            self.assertNotContains(exported, value)
        self.assertNotContains(self.c.get("/team/"), "confidential")
        for invalid in ("seat=1&seat=1", "from=2024-02-31", "from=2025-01-01&through=2024-01-01",
                        "group=other", "mark=999999999999999999999"):
            self.assertEqual(self.c.get(URL + "?" + invalid).status_code, 400)
        self.assertEqual(self.c.get(URL + "export/").status_code, 403)

    def test_snapshot_paging_and_no_partial_export(self):
        Audit.objects.bulk_create([Audit(workspace=self.ws, action="close.closed") for _ in range(admin.EXPORT+1)])
        page = self.c.get(URL)
        self.assertTrue(page.context["more"])
        params = page.context["params"]
        self.assertEqual(self.c.get(URL + "export/?" + params).status_code, 422)
        batch = page.context["items"]
        older = self.c.get(URL + "?" + params + "&before=" + str(batch[-1]["event"]))
        self.assertEqual(len(older.context["items"]), admin.PAGE)
        self.assertLess(older.context["items"][0]["event"], batch[-1]["event"])

    def test_owner_transfer_and_join_default_to_minimum(self):
        user = User.objects.create_user("joined@site.test")
        client = Client()
        client.force_login(user)
        Invitation.objects.create(workspace=self.ws, email=user.username, token="join")
        self.assertEqual(client.post("/choose/", dict(action="join", token="join")).status_code, 302)
        joined = Membership.objects.get(user=user, workspace=self.ws)
        self.assertFalse(governance.may_export(joined))
        stale = self.fields("allow")
        self.assertEqual(self.c.post("/team/", dict(action="transfer", membership=joined.pk,
            confirm="yes", workspace=self.ws.pk)).status_code, 302)
        self.assertEqual(self.c.post(URL, stale).status_code, 403)
        self.assertFalse(governance.may_export(self.owner_seat))
        self.assertEqual(client.get(URL).status_code, 200)

    def test_access_change_race_and_rollback(self):
        form = self.fields("allow")
        with patch("enterprise.ops.audit", side_effect=RuntimeError("interrupted")):
            with self.assertRaises(RuntimeError):
                self.c.post(URL, form)
        self.assertFalse(governance.may_export(self.peer))
        barrier = Barrier(2)
        def post(_):
            try:
                client = Client()
                client.cookies = self.c.cookies.copy()
                barrier.wait(timeout=6)
                return client.post(URL, form).status_code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(post, range(2))), [302, 409])
        self.assertEqual(Audit.objects.filter(action="export.allowed").count(), 1)

    def test_directory_orders_removal_and_reactivation(self):
        user = User.objects.create_user("service@site.test")
        resource = dict(schemas=[governance.USER_SCHEMA], id=str(uuid4()), userName=user.username, active=True)
        def sync(revision, active=True):
            governance.sync_reviewer(self.owner_seat, user, resource | dict(active=active), revision=revision)
        sync(2)
        prior = Membership.objects.get(user=user)
        self.assertFalse(prior.can_export)
        sync(2)
        client = self.signed_in(prior)
        sync(5, False)
        sync(5, False)
        self.assertEqual(client.get("/cases/").status_code, 403)
        for revision in (1, 2, 4, 5, None):
            with self.assertRaises(store.Conflict):
                sync(revision)
        with self.assertRaises(PermissionDenied):
            governance.sync_reviewer(self.owner_seat, user, resource | dict(id=str(uuid4())), revision=8)
        sync(6)
        current = Membership.objects.get(user=user)
        self.assertNotEqual(prior.pk, current.pk)
        self.assertEqual(client.get("/cases/").status_code, 403)
        self.assertEqual(self.signed_in(current).get("/cases/").status_code, 200)
        self.assertFalse(current.can_export)
        with transaction.atomic():
            store._workspace(current)
            self.assertFalse(DirectoryWatermark.objects.exists())
            store._workspace(self.other)
            self.assertFalse(DirectoryWatermark.objects.exists())
            store._workspace(self.owner_seat)
            self.assertEqual(DirectoryWatermark.objects.get().revision, 6)
        self.assertEqual(self.c.post(URL, self.fields("remove", current)).status_code, 302)
        with self.assertRaises(store.Conflict):
            sync(6)
        self.assertFalse(Membership.objects.filter(user=user).exists())

    def test_legacy_directory_cannot_replay_active(self):
        user = User.objects.create_user("service@site.test")
        resource = dict(schemas=[governance.USER_SCHEMA], id=str(uuid4()), userName=user.username, active=True)
        governance.sync_reviewer(self.owner_seat, user, resource)
        governance.sync_reviewer(self.owner_seat, user, resource | dict(active=False))
        with self.assertRaises(store.Conflict):
            governance.sync_reviewer(self.owner_seat, user, resource)
