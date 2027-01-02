"""Exercise PostgreSQL leases and interleavings without a live queue or key."""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.test import TransactionTestCase
from django.utils import timezone

from pilot import finance, store
from . import jobs
from .models import ImportJob, Membership, Workspace


class ImportTests(TransactionTestCase):
    def setUp(self):
        self.a, self.b = [
            Membership.objects.create(user=User.objects.create_user(name),
                                      workspace=Workspace.objects.create(name=name), role="owner")
            for name in ("First", "Second")
        ]
        self.raw = (settings.ROOT / "examples/pilot/aster.csv").read_bytes()
        self.data = finance.parse(self.raw, "csv")
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        state = self.settings(STATE=Path(directory.name))
        state.enable()
        self.addCleanup(state.disable)

    def enqueue(self):
        return jobs.enqueue(self.a, 0, self.raw, "csv")

    def test_quarantine_and_scope(self):
        job = self.enqueue()
        self.assertNotIn(b"South", bytes(job.payload))
        self.assertEqual(ImportJob.objects.count(), 0)
        with self.assertRaises(store.Conflict):
            jobs.lookup(self.b, job.pk)
        self.assertFalse(jobs.recent(self.b))
        with self.assertRaises(store.Conflict):
            jobs.accept(self.a, job.pk)
        claim = jobs._claim(self.a)
        self.assertIsNone(jobs._claim(self.a))
        jobs._publish(self.a, claim, self.data, "")
        ready = jobs.lookup(self.a, job.pk)
        self.assertNotIn(b"South", bytes(ready.payload))
        self.assertEqual(jobs.result(self.a, job.pk), self.data)
        revision = jobs.accept(self.a, job.pk)
        self.assertEqual(jobs.accept(self.a, job.pk), revision)
        self.assertFalse(jobs.lookup(self.a, job.pk).payload)
        self.assertEqual(store.history(self.a), [revision])

    def test_stale_delivery_and_attempt_cap(self):
        job = self.enqueue()
        first = jobs._claim(self.a)
        with transaction.atomic():
            store._workspace(self.a, write=True)
            ImportJob.objects.update(lease=timezone.now() - timedelta(seconds=1))
        second = jobs._claim(self.a)
        jobs._publish(self.a, first, self.data, "")
        self.assertEqual(jobs.lookup(self.a, job.pk).state, "running")
        jobs._publish(self.a, second, None, "")
        failed = jobs.lookup(self.a, job.pk)
        self.assertEqual(failed.state, "failed")
        self.assertFalse(failed.payload)

    def test_capacity_cancellation_and_expiry(self):
        for _ in range(3):
            self.enqueue()
        with self.assertRaises(finance.Hold):
            self.enqueue()
        claim = jobs._claim(self.a)
        jobs.cancel(self.a, claim.pk)
        jobs._publish(self.a, claim, self.data, "")
        self.assertEqual(jobs.lookup(self.a, claim.pk).state, "canceled")
        self.enqueue()
        with transaction.atomic():
            store._workspace(self.a, write=True)
            ImportJob.objects.update(created=timezone.now() - jobs.TTL)
        self.assertFalse(jobs.recent(self.a))

    def test_generation_and_removal(self):
        job = self.enqueue()
        claim = jobs._claim(self.a)
        store.save(self.a, 0, self.data)
        jobs._publish(self.a, claim, self.data, "")
        self.assertEqual(jobs.lookup(self.a, job.pk).state, "canceled")
        jobs.enqueue(self.a, 1, self.raw, "csv")
        claim = jobs._claim(self.a)
        Membership.objects.filter(pk=self.a.pk).delete()
        with self.assertRaises(PermissionDenied):
            jobs._publish(self.a, claim, self.data, "")
        successor = Membership.objects.create(workspace=self.a.workspace,
                                             user=self.a.user, role="owner")
        with transaction.atomic():
            store._workspace(successor, write=True)
            self.assertFalse(ImportJob.objects.exists())

    def test_deletion_rollback_and_late_completion(self):
        self.enqueue()
        claim = jobs._claim(self.a)
        with patch("enterprise.jobs.purge", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                store.erase(self.a, 0)
        self.assertEqual(jobs.lookup(self.a, claim.pk).state, "running")
        store.erase(self.a, 0)
        with self.assertRaises(store.Conflict):
            jobs._publish(self.a, claim, self.data, "")
        self.assertFalse(jobs.recent(self.a))
        self.assertFalse(store.history(self.a))

    def test_worker_retries_and_held_replacement(self):
        job = self.enqueue()
        with patch("enterprise.jobs._parse", side_effect=[TimeoutError(), self.data]):
            self.assertTrue(jobs.work_once())
            self.assertEqual(jobs.lookup(self.a, job.pk).state, "queued")
            self.assertTrue(jobs.work_once())
        original = jobs.accept(self.a, job.pk)
        replacement = jobs.enqueue(self.a, 1, self.raw, "csv")
        with patch("enterprise.jobs._parse", side_effect=finance.Hold("Check this total.")):
            jobs.work_once()
        held = jobs.lookup(self.a, replacement.pk)
        self.assertEqual(held.state, "held")
        self.assertFalse(held.payload)
        with self.assertRaises(store.Conflict):
            jobs.accept(self.a, held.pk)
        self.assertEqual(store.history(self.a), [original])

    def test_duplicates_release_quarantine_and_capacity(self):
        saved = store.save(self.a, 0, self.data)
        for _ in range(4):
            duplicate = jobs.enqueue(self.a, 1, self.raw, "csv")
            claim = jobs._claim(self.a)
            jobs._publish(self.a, claim, self.data, "")
            result = jobs.lookup(self.a, duplicate.pk)
            self.assertEqual(result.state, "duplicate")
            self.assertFalse(result.payload)
            self.assertEqual(result.revision_id, saved.pk)
        self.assertEqual(store.history(self.a), [saved])

    def test_restore_gate_and_replay(self):
        from . import retention
        from .models import Audit
        retention.initialize()

        store.save(self.a, 0, self.data)
        unaffected = store.save(self.b, 0, self.data)
        retention.erase(self.a, 1)
        retention.check()
        # Simulate the pre-delete contents of a restored database.
        Audit.objects.filter(workspace=self.a.workspace).delete()
        store.save(self.a, 2, self.data)
        jobs.enqueue(self.a, 3, self.raw, "csv")
        with self.assertRaises(RuntimeError):
            retention.check()
        retention.check(replay=True)
        self.assertEqual(store.history(self.a), [])
        self.assertEqual(jobs.recent(self.a), [])
        self.assertEqual(store.history(self.b), [unaffected])
        fresh = store.save(self.a, 4, self.data)
        retention.check(replay=True)
        self.assertEqual(store.history(self.a), [fresh])

    def test_delivery_retry_and_invalid_pairs(self):
        from uuid import uuid4
        key = str(uuid4())
        job = jobs.enqueue(self.a, 0, self.raw, "csv", request_id=key)
        self.assertEqual(jobs.enqueue(self.a, 0, self.raw, "csv", request_id=key), job)
        with self.assertRaises(store.Conflict):
            jobs.enqueue(self.a, 0, self.raw + b"\n", "csv", request_id=key)
        self.assertEqual(len(jobs.recent(self.a)), 1)
        first = store.save(self.a, 0, self.data)
        last = store.save(self.a, 1, finance.parse(
            (settings.ROOT / "examples/pilot/aster-third.csv").read_bytes(), "csv"))
        self.client.force_login(self.a.user)
        self.client.post("/choose/", {"action": "open", "membership": self.a.pk})
        for pair in [(last.pk, first.pk), (first.pk, first.pk), (first.pk, 0)]:
            self.assertEqual(self.client.get("/", {"earlier": pair[0], "later": pair[1]}).status_code, 409)
            self.assertEqual(self.client.get(f"/brief/?revisions={pair[0]},{pair[1]}").status_code, 409)
        self.assertEqual(self.client.get("/?earlier=1&earlier=2&later=3").status_code, 409)
