"""Local observability without billing values, URLs or identifiers."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TransactionTestCase

from . import jobs, ops
from .models import Audit, Membership, Workspace


class Rehearsal(TransactionTestCase):
    """All operator state, including encryption key and counters, is temporary."""

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        override = self.settings(STATE=root, OPS_PATH=root / "operations.sqlite3")
        override.enable()
        self.addCleanup(override.disable)

    def owner(self, name):
        return Membership.objects.create(workspace=Workspace.objects.create(name=name),
                                         role="owner", user=User.objects.create_user(name))

    def signed_in(self, member):
        client = Client()
        client.force_login(member.user)
        client.post("/choose/", {"action": "open", "membership": member.pk})
        return client

    def submit(self, client, token, raw):
        upload = SimpleUploadedFile("fictional.csv", raw)
        return client.post("/preview/", {"file": upload, "token": token})


class Monitoring(Rehearsal):
    def test_audit_and_redaction(self):
        owner = self.owner("Synthetic")
        client = self.signed_in(owner)
        token = client.get("/").context["token"]
        raw = (settings.ROOT / "examples/pilot/aster.csv").read_bytes()
        pending = self.submit(client, token, raw)
        jobs.work_once()
        preview = client.get(pending.url)
        client.post("/save/", {"token": preview.context["token"], "scope": "yes"})
        review = client.get("/")
        self.assertEqual(client.get(review.context["brief_url"]).status_code, 200)
        confirm = client.get("/delete/").context["token"]
        with patch("enterprise.reviews.retention.erase", side_effect=RuntimeError("private")):
            failure = client.post("/delete/", {"token": confirm, "confirm": "yes"})
        self.assertEqual(failure.status_code, 503)
        events = Audit.objects.filter(workspace=owner.workspace, actor=owner.user)
        actions = set(events.values_list("action", flat=True))
        self.assertLessEqual({"review.read", "import.queued", "preview.read",
                              "brief.exported", "purge.failed"}, actions)
        report = ops.summary(settings.OPS_PATH)
        for metric in ("queue_delay", "ready", "server_error", "purge_failed"):
            self.assertEqual(report[metric]["count"], 1)
        for value in ("522", "South", "Synthetic", "fictional.csv", "/preview/", "private"):
            self.assertNotIn(value.encode(), settings.OPS_PATH.read_bytes())
            self.assertFalse(any(value in action for action in actions))

    def test_expiry_and_unavailable_storage(self):
        with patch("enterprise.ops.time", return_value=3600):
            ops.observe("failed", 10)
        ops.observe("request", 100)
        self.assertEqual(ops.summary(settings.OPS_PATH),
                         {"request": {"count": 1, "mean_ms": 100, "max_ms": 100}})
        with self.settings(OPS_PATH=settings.STATE), patch("enterprise.ops.sys.stderr") as sink:
            ops.observe("request")
            self.assertIn("unavailable", str(sink.write.call_args_list))

    def test_operator_incident_pause_and_resume(self):
        from pilot import finance, store
        owner = self.owner("Incident exercise")
        client = self.signed_in(owner)
        raw = (settings.ROOT / "examples/pilot/aster.csv").read_bytes()
        first = store.save(owner, 0, finance.parse(raw, "csv"))
        next_bill = (settings.ROOT / "examples/pilot/aster.xlsx").read_bytes()
        waiting = jobs.enqueue(owner, 1, next_bill, "xlsx")
        running = jobs._claim(owner)
        queued = jobs.enqueue(owner, 1, next_bill, "xlsx")
        token = client.get("/").context["token"]
        ops.set_pause(True)
        self.assertContains(self.submit(client, token, raw), "Imports paused", status_code=503)
        jobs._publish(owner, running, finance.parse(next_bill, "xlsx"), "")
        self.assertEqual(jobs.lookup(owner, waiting.pk).state, "canceled")
        self.assertFalse(jobs.work_once())
        self.assertEqual(store.history(owner), [first])
        self.assertEqual(client.get(f"/period/{first.pk}/brief/").status_code, 200)
        ops.set_pause(False)
        self.assertTrue(jobs.work_once())
        ops.set_pause(True)
        with self.assertRaises(finance.Hold):
            jobs.accept(owner, queued.pk)
        ops.set_pause(False)
        self.assertEqual(jobs.accept(owner, queued.pk).data["total"], "602.00")
        self.assertEqual(len(store.history(owner)), 2)
