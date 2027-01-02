"""Shared admission, worker and session tests against disposable PostgreSQL."""
from concurrent.futures import ThreadPoolExecutor
import os
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from cryptography.fernet import Fernet
from django.contrib.auth.models import User
from django.db import connection, connections, transaction
from django.test import override_settings

from pilot import finance
from . import jobs, shared
from .test_ops import Rehearsal


def race(action):
    start = Barrier(2, timeout=5)

    def attempt(i):
        try:
            start.wait()
            return action(i)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        return sorted(pool.map(attempt, range(2)))


class Shared(Rehearsal):
    def setUp(self):
        super().setUp()
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM enterprise_admission")

    def test_two_servers_reserve_only_one_last_place(self):
        def register(i):
            with transaction.atomic():
                if not shared.registration_available():
                    return False
                User.objects.create_user(f"member{i}@team.test")
                return True
        with patch.dict(os.environ, YAWN_FREE_ACCOUNTS="1"):
            self.assertEqual(race(register), [False, True])

    def test_shared_clock_and_atomic_reservations(self):
        self.assertEqual(race(lambda i: shared.admit("identity", 1, 1)), [False, True])
        self.assertTrue(shared.admit("preview", 20, 20))
        self.assertFalse(shared.admit("preview", 1, 20))
        with connection.cursor() as cursor:
            cursor.execute("UPDATE enterprise_admission SET at_time = clock_timestamp() - interval '61 seconds'")
        self.assertTrue(shared.admit("identity", 1, 1))
        self.assertTrue(shared.admit("preview", 20, 20))

    def test_worker_disconnect(self):
        self.assertFalse(shared.ready())
        with shared.lease() as poll:
            poll()
            self.assertTrue(shared.ready())
            with self.assertRaises(RuntimeError), shared.lease():
                self.fail("Two workers acquired one lease")
        self.assertFalse(shared.ready())

    @override_settings(SHARED_REHEARSAL=True, IMPORT_CIPHER=Fernet(Fernet.generate_key()))
    @patch.dict(os.environ, YAWN_FREE_MB_PER_MINUTE="1")
    def test_retry_preserves_budget_and_other_workspace_evidence(self):
        first, second = self.owner("one"), self.owner("two")
        request_id = str(uuid4())
        raw = b"0" * 600_000
        job = jobs.enqueue(first, 0, raw, "csv", request_id=request_id)
        self.assertEqual(jobs.enqueue(first, 0, raw, "csv", request_id=request_id), job)
        with self.assertRaisesMessage(finance.Hold, "service is busy"):
            jobs.enqueue(second, 0, raw, "csv")
        jobs.enqueue(second, 0, b"1" * 400_000, "csv")
        self.assertEqual(jobs._open(job, "raw"), raw)
