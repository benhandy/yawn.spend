"""Reject unknown or missing application migration history, including a failed rollback."""
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder
from django.test import TestCase

from . import readiness


class MigrationGuard(TestCase):
    def test_forward_drift_is_not_an_empty_upgrade_plan(self):
        self.assertTrue(readiness.schema_current())
        MigrationRecorder(connection).record_applied("enterprise", "9999_unrecognized_change")
        self.assertFalse(readiness.schema_current())
        self.assertFalse(readiness.diagnose()["migrations"])

    def test_pending_migration_is_not_servable(self):
        recorder = MigrationRecorder(connection)
        recorder.record_unapplied("enterprise", "0024_activity_history")
        self.assertFalse(readiness.diagnose()["migrations"])
