import json
from datetime import timedelta
from unittest.mock import patch

from django.db import transaction
from django.utils import timezone

from pilot import store
from . import diagnostics, ops, recovery
from .models import Audit, ImportJob
from .test_ops import Rehearsal


class Diagnostics(Rehearsal):
    def test_audit_checkpoint_covers_actor_target_and_content(self):
        owner = self.owner("Synthetic")
        ops.audit(owner, "access.reviewed", subject=owner.pk)
        before = recovery.audit_inventory()
        self.assertEqual(before["events"], 1)
        Audit.objects.update(subject_seat=None)
        self.assertNotEqual(before, recovery.audit_inventory())
        Audit.objects.update(subject_seat=owner.pk)
        self.assertEqual(before, recovery.audit_inventory())
        Audit.objects.update(action="unknown")
        self.assertNotEqual(before, recovery.audit_inventory())

    def test_ops_counts_and_protected_probe(self):
        checks = dict(migrations=True, row_policies=True, runtime_role=True, worker=False, deletion_ledger=True)
        for name in ("FictionalRed", "FictionalBlue"):
            owner = self.owner(name)
            with transaction.atomic():
                ws = store._workspace(owner, write=True)
                job = ImportJob.objects.create(workspace=ws, seat_id=owner.pk, actor_id=owner.user_id,
                    generation=0, extension="csv", message="sensitive", payload=b"private")
                ImportJob.objects.filter(pk=job.pk).update(created=timezone.now()-timedelta(seconds=90))
        ops.observe("access_denied")
        with patch.object(diagnostics.recovery, "custody", side_effect=OSError("confidential")):
            result = diagnostics.report(checks)
        self.assertEqual(result["imports"]["queued"], 2)
        self.assertIn("inspect_import_backlog", result["signals"])
        self.assertIn("check_worker_lease", result["signals"])
        self.assertIn("check_snapshot_and_checkpoint", result["signals"])
        self.assertEqual(result["last_24_utc_buckets"]["access_denied"]["count"], 1)
        for word in ("Fictional", "sensitive", "private", "confidential", "workspace_id"):
            self.assertNotIn(word, json.dumps(result))
        with patch.object(diagnostics, "queue") as probe:
            held = diagnostics.report(checks | {"row_policies": False})
            probe.assert_not_called()
            self.assertIn("keep_service_offline", held["signals"])
