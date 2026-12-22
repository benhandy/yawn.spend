"""Real PostgreSQL transactions, including two competing corrections."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.db import connections, transaction
from django.test import TransactionTestCase
from django.utils import timezone

from pilot import store, finance
from .models import Membership, Revision, Workspace, Audit


class Isolation(TransactionTestCase):
    def setUp(self):
        self.a, self.b = [
            Membership.objects.create(user=User.objects.create_user(name),
                                      workspace=Workspace.objects.create(name=name), role="owner")
            for name in ("Aster", "Birch")
        ]
        self.data = finance.parse((settings.ROOT / "examples/pilot/aster.csv").read_bytes(), "csv")

    def test_connection_reuse_and_removal(self):
        ra = store.save(self.a, 0, self.data)
        rb = store.save(self.b, 0, self.data)
        self.assertEqual(Revision.objects.count(), 0)
        for seat, row in [(self.a, ra), (self.b, rb)]:
            with transaction.atomic():
                store.history(seat)
                self.assertEqual(list(Revision.objects.all()), [row])
            self.assertFalse(Revision.objects.exists())
        store.erase(self.a, 1)
        self.assertEqual(store.history(self.b), [rb])
        with self.assertRaises(store.Conflict):
            store.save(self.a, 0, self.data)
        Membership.objects.filter(pk=self.b.pk).delete()
        with self.assertRaises(PermissionDenied):
            store.history(self.b)

    def test_racing_replacements(self):
        store.save(self.a, 0, self.data)
        gate = Barrier(2)

        def correct(amount):
            try:
                data = finance.parse(("date,provider,amount,currency\n" + "".join(
                    f"2026-01-{day},North,{amount},USD\n" for day in range(26, 31)
                )).encode(), "csv")
                gate.wait(timeout=10)
                store.save(self.a, 1, data)
                return True
            except store.Conflict:
                return False
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(correct, [8, 9]), [True, False])
        self.assertEqual(store.history(self.a)[0].version, 2)
        self.assertEqual(Audit.objects.count(), 2)

    def test_expiry_and_revision_binding(self):
        row = store.save(self.a, 0, self.data)
        self.client.force_login(self.a.user)
        self.client.post("/choose/", {"action": "open", "membership": self.a.pk})
        self.assertEqual(self.client.get("/brief/").status_code, 409)
        url = f"/brief/?revisions={row.pk}"
        self.assertEqual(self.client.get(url).status_code, 200)
        store.erase(self.a, 1)
        store.save(self.a, 2, self.data)
        self.assertEqual(self.client.get(url).status_code, 409)
        Session.objects.update(expire_date=timezone.now())
        self.assertRedirects(self.client.get("/"), "/login/?next=/")

    def test_open_reviewer_session(self):
        reviewer = Membership.objects.create(workspace=self.a.workspace, role="reviewer",
                                             user=User.objects.create_user("reader"))
        row = store.save(self.a, 0, self.data)
        self.client.force_login(reviewer.user)
        self.client.post("/choose/", {"action": "open", "membership": reviewer.pk})
        url = f"/period/{row.pk}/brief/"
        self.assertEqual(self.client.get(url).status_code, 200)
        for path in ("preview", "save", "delete"):
            self.assertEqual(self.client.post(f"/{path}/").status_code, 403)
        reviewer.delete()
        for path in ("/", url, "/example.csv"):
            self.assertEqual(self.client.get(path).status_code, 403)

    def test_deferred_review_and_identity_boundary(self):
        from unittest.mock import Mock
        from .boundaries import ReviewTask, managed_member

        provider = Mock()
        provider.verified_user_id.return_value = self.a.user_id
        seat = managed_member(provider, "fixture", self.a.workspace_id)
        provider.verified_user_id.assert_called_once_with("fixture", require_mfa=True)
        with self.assertRaises(PermissionDenied):
            managed_member(provider, "fixture", self.b.workspace_id)
        row = store.save(seat, 0, self.data)
        task = ReviewTask(seat.user_id, seat.pk, seat.workspace_id, 1, (row.pk,))
        self.assertEqual(task.run(), finance.review(self.data))
        store.erase(seat, 1)
        with self.assertRaises(store.Conflict):
            task.run()
        seat.delete()
        with self.assertRaises(PermissionDenied):
            task.run()

    def test_hosted_options_require_explicit_secrets(self):
        from django.core.exceptions import ImproperlyConfigured
        from .boundaries import hosted_options

        with self.assertRaises(ImproperlyConfigured):
            hosted_options({})
        profile = hosted_options(dict(SPEND_HOST="app.example.test", SPEND_SECRET="x"*60,
            PGHOST="db.example.test", PGUSER="runtime", PGPASSWORD="fiction",
            PGDATABASE="fixture", PGSSLROOTCERT="/test/ca"))
        self.assertTrue(profile["SESSION_COOKIE_SECURE"])
        self.assertEqual(profile["AUTHENTICATION_BACKENDS"], [])
        self.assertEqual(profile["DATABASES"]["default"]["OPTIONS"]["sslmode"], "verify-full")
