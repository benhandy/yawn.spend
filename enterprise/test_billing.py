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
