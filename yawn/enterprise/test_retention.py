import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import TransactionTestCase

from . import retention


class RecoveryFence(TransactionTestCase):
    def test_missing_unconfirmed_and_unrelated_ledger(self):
        with TemporaryDirectory() as directory, self.settings(STATE=Path(directory)):
            with self.assertRaises(sqlite3.OperationalError):
                retention.check()
            retention.initialize()
            with self.assertRaises(RuntimeError):
                retention.initialize()
            retention.check()
            with retention.ledger() as db, db:
                db.execute("INSERT INTO receipts VALUES (1, 'pending', 0)")
            with self.assertRaisesRegex(RuntimeError, 'Unconfirmed'):
                retention.check(replay=True)
            with retention.ledger() as db, db:
                db.execute("UPDATE origin SET lineage='foreign'")
            with self.assertRaisesRegex(RuntimeError, 'lineage'):
                retention.check(replay=True)
