"""Fictional publisher, scheduled checks and one-time owner key download."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from hashlib import sha256
from threading import Barrier
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import connections, transaction

from pilot import store
from . import inbox, ingest, watch
from .models import InboxObject, Membership, UsageSource
from .test_ingest import CORRECTION, ONE, TWO, SourceFixture


class Inbox(SourceFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(self.settings(STAGE_REHEARSAL=True, IMPORT_CIPHER=Fernet(Fernet.generate_key())))

    def bind(self, automatic="yes"):
        self.connect(kind="inbox", automatic=automatic)
        self.key = self.change("key")["key"]

    def send(self, raw, sequence=1):
        return inbox.publish(self.key, raw, sequence, now=self.now)

    def tick(self):
        self.assertTrue(ingest.tick(self.a, now=self.now))

    @transaction.atomic
    def stored(self):
        return UsageSource.objects.select_related("payload").get(workspace=store._workspace(self.a))

    def test_delete_rechecks_receipt_and_worker_changes_before_erasing(self):
        from . import retention
        retention.initialize()
        self.bind()
        owner = self.signed_in(self.a)
        before = owner.get("/delete/")
        self.assertContains(before, "Scheduled source")
        self.send(ONE)

        def stale(page):
            response = owner.post("/delete/", {"token": page.context["token"], "confirm": "yes"})
            self.assertContains(response, "This request deleted nothing", status_code=409)

        stale(before)
        queued = owner.get("/delete/")
        self.assertContains(queued, "queued delivery")
        self.tick()
        stale(queued)
        self.assertEqual(watch.read(self.a)["result"]["used"], "$92,000")
        checked = owner.get("/delete/")
        self.assertContains(checked, "1 accepted day in this cycle")
        self.assertEqual(owner.post("/delete/", {"token": checked.context["token"], "confirm": "yes"}).status_code, 302)
        self.assertFalse(watch.read(self.a)["rows"])

    def test_gaps_recovery_and_correction_preserve_original(self):
        self.bind()
        self.assertTrue(self.send(ONE))
        sealed = self.stored()
        self.assertNotIn(b"Northstar", bytes(sealed.payload.envelope))
        self.assertNotIn(self.key, str(self.source()))
        self.assertEqual(sealed.payload.publisher_hash, sha256(self.key.encode()).hexdigest())
        self.assertFalse(watch.read(self.a)["rows"])
        self.assertFalse(self.send(ONE))
        with self.assertRaises(ValueError):
            self.send(TWO, 2)
        self.tick()
        self.assertFalse(self.stored().payload.envelope)
        self.assertFalse(self.send(ONE))
        self.assertEqual(watch.read(self.a)["result"]["used"], "$92,000")
        self.send(TWO.replace(b"04-02", b"04-03"), 2)
        self.tick()
        self.assertIn("Expected 2026-04-02", self.source()["detail"])
        self.assertEqual(self.source()["cursor"], "2026-04-01")
        self.send(TWO, 3)
        self.tick()
        old = watch.read(self.a)
        self.assertEqual(old["result"]["used"], "$182,000")
        self.assertEqual(old["provenance"]["sequence"], 3)
        self.assertEqual(old["provenance"]["digest"], sha256(TWO).hexdigest())
        self.send(TWO, 4)
        self.tick()
        self.assertEqual(self.source()["status"], "duplicate")
        self.send(CORRECTION, 5)
        self.tick()
        self.assertTrue(self.source()["corrected"])
        with self.assertRaises(ValueError):
            self.change("accept")
        with self.assertRaises(ValueError):
            self.send(TWO, 6)
        self.assertEqual(watch.read(self.a)["version"], old["version"])
        self.change("accept", corrected="yes")
        final = watch.read(self.a)
        self.assertEqual(final["result"]["used"], "$110,000")
        self.assertFalse(final["provenance"]["automatic"])
        self.assertEqual(final["history"][1]["provenance"], old["provenance"])
        self.assertFalse(self.stored().payload.envelope)

    def test_bounds_order_pause_transfer_and_deletion(self):
        with self.settings(STAGE_REHEARSAL=False), self.assertRaises(ValueError):
            self.connect(kind="inbox")
        with self.assertRaises(ValueError):
            self.connect(kind="csv")
        self.bind()
        for raw, seq in [(b"", 1), (ONE[:-1], 1), (b"x" * 65536 + b"\n", 1), (ONE, 0), (ONE, 2**53)]:
            with self.assertRaises(ValueError):
                self.send(raw, seq)
        self.send(ONE, 8)
        self.tick()
        for seq in (7, 8):
            with self.assertRaises(ValueError):
                self.send(TWO, seq)
        with self.assertRaises(ValueError):
            inbox.publish(self.key, TWO, 9, now=self.now - timedelta(seconds=1))
        self.change("pause")
        with self.assertRaises(PermissionDenied):
            self.send(TWO, 9)
        self.change("resume")
        self.send(TWO, 9)
        self.a.user.is_active = False
        self.a.user.save()
        with self.assertRaises(PermissionDenied):
            self.tick()
        with self.assertRaises(PermissionDenied):
            self.send(TWO, 9)
        self.a.user.is_active = True
        self.a.user.save()
        store.erase(self.a, 0)
        with self.assertRaises(PermissionDenied):
            self.send(TWO, 9)
        self.assertFalse(ingest.tick(self.a, now=self.now))
        self.assertFalse(watch.read(self.a)["rows"])

    def test_tenant_binding(self):
        self.bind()
        self.send(ONE)
        with transaction.atomic():
            store._workspace(self.b)
            self.assertFalse(UsageSource.objects.exists())

    def test_review_access_and_one_time_rotation(self):
        client = self.signed_in(self.a)
        self.assertContains(client.get("/budget/"), "Create private inbox")
        self.connect(kind="inbox")
        page = client.get("/budget/")
        form = {"action": "source-key", "token": page.context["token"]}
        response = client.post("/budget/", form)
        self.assertIn("no-store", response["Cache-Control"])
        self.key = response.content.decode().strip()
        self.assertNotContains(client.get("/budget/"), self.key)
        self.assertEqual(client.post("/budget/", form).status_code, 409)
        reviewer = Membership.objects.create(workspace=self.a.workspace, role="reviewer",
                                              user=User.objects.create_user("Visitor"))
        reader = self.signed_in(reviewer)
        review = reader.get("/budget/")
        self.assertNotContains(review, "publisher key")
        self.assertEqual(reader.post("/budget/", dict(form, token=review.context["token"])).status_code, 403)
        self.send(ONE)
        with self.assertRaises(ValueError):
            self.change("key")
        fresh = self.change("key", rotate="yes")["key"]
        self.assertFalse(self.stored().payload.envelope)
        with self.assertRaises(PermissionDenied):
            self.send(TWO, 2)
        self.key = fresh
        self.send(TWO, 2)
        self.change("disconnect")
        with self.assertRaises(PermissionDenied):
            self.send(TWO, 3)

    def test_interruption_retry_and_quarantine(self):
        self.bind()
        with self.assertRaises(RuntimeError), transaction.atomic():
            self.send(ONE)
            raise RuntimeError("interrupted")
        self.assertEqual(self.stored().sequence, 0)
        self.send(ONE)
        with self.assertRaises(RuntimeError), transaction.atomic():
            self.tick()
            raise RuntimeError("interrupted")
        self.assertFalse(watch.read(self.a)["rows"])
        self.assertTrue(self.stored().queued)
        with patch("enterprise.inbox.load", side_effect=OSError):
            for minutes in (1, 2, 4, 8):
                self.tick()
                self.now += timedelta(minutes=minutes)
                self.assertEqual(self.source()["due"], self.now)
            self.tick()
        self.assertEqual(self.source()["detail"], inbox.QUARANTINE)
        self.now += timedelta(hours=1)
        self.tick()
        self.assertFalse(watch.read(self.a)["rows"])
        self.assertEqual(self.change("refresh")["status"], "accepted")

    def test_object_substitution_and_expiry_while_paused(self):
        self.bind(automatic="no")
        self.send(ONE)
        old = self.stored()
        self.tick()
        self.change("reject")
        self.send(TWO, 2)
        with transaction.atomic():
            InboxObject.objects.filter(source_id=store._workspace(self.a, write=True).pk).update(envelope=old.payload.envelope)
        self.tick()
        self.assertEqual(self.source()["detail"], inbox.QUARANTINE)
        self.send(TWO, 3)
        self.tick()
        self.assertTrue(self.source()["pending"])
        self.change("pause")
        self.now += inbox.TTL
        self.tick()
        self.assertFalse(self.stored().payload.envelope)
        self.assertFalse(self.source()["pending"])
        self.assertFalse(watch.read(self.a)["rows"])

    def test_concurrent_publish_and_duplicate_worker(self):
        self.bind()
        start = Barrier(2)

        def race(operation):
            try:
                start.wait(timeout=5)
                return operation()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            for action in [lambda: self.send(ONE), lambda: ingest.tick(self.a, now=self.now)]:
                tasks = [pool.submit(race, action) for _ in range(2)]
                self.assertEqual(sorted(task.result(timeout=15) for task in tasks), [False, True])
        self.assertEqual(len(watch.read(self.a)["history"]), 2)

    def test_approval_interruption_requeues_validation_not_consent(self):
        self.bind(automatic="no")
        self.send(ONE)
        self.tick()
        with patch("enterprise.inbox.load", side_effect=OSError):
            self.assertEqual(self.change("accept")["status"], "retry")
        with self.assertRaises(ValueError):
            self.send(TWO, 2)
        self.now += timedelta(minutes=1)
        self.tick()
        self.assertEqual(self.source()["status"], "review")
        self.assertFalse(watch.read(self.a)["rows"])
        self.assertEqual(self.change("accept")["status"], "accepted")

    def test_private_proposal_requires_current_owner_scope(self):
        self.bind(automatic="no")
        self.send(ONE)
        self.tick()
        reviewer = Membership.objects.create(workspace=self.a.workspace, role="reviewer", user=self.b.user)
        with transaction.atomic():
            store._workspace(self.a)
            self.assertTrue(InboxObject.objects.get().pending)
            store._workspace(reviewer)
            self.assertFalse(InboxObject.objects.exists())
            self.assertEqual(UsageSource.objects.get().pending, [])
            store._workspace(self.b)
            self.assertFalse(InboxObject.objects.exists())
        self.assertEqual(ingest.read(reviewer)["status"], "review")
        self.assertEqual(ingest.read(reviewer)["pending"], [])

    def test_exporter_restarts_from_database_cursor_and_never_skips_a_gap(self):
        from django.conf import settings
        from .inbox_publish import poll
        self.bind(automatic="no")
        directory = settings.STATE / "exporter"
        directory.mkdir(mode=0o700)
        (directory / "2.csv").write_bytes(TWO)
        partial = directory / "partial"
        partial.write_bytes(ONE)
        with patch("enterprise.ingest.timezone.now", return_value=self.now), patch("enterprise.retention.check"):
            self.assertEqual(poll(directory, self.key), "waiting")
            (directory / "1.csv").symlink_to(partial)
            with self.assertRaises(OSError):
                poll(directory, self.key)
            partial.replace(directory / "1.csv")
            self.assertEqual(poll(directory, self.key), "queued")
            self.tick()
            self.assertEqual(poll(directory, self.key), "review")
            self.change("accept")
            self.assertEqual(poll(directory, self.key), "queued")
            self.tick()
            self.assertEqual(self.source()["sequence"], 2)
            self.change("disconnect")
            with self.assertRaises(PermissionDenied):
                poll(directory, self.key)

    def test_running_relay_poll_and_backoff(self):
        from .inbox_publish import follow
        with patch("enterprise.inbox_publish.poll", side_effect=["waiting", OSError(), OSError(), "queued",
                   PermissionDenied()]), patch("enterprise.inbox_publish.time.sleep") as sleep, patch("builtins.print"):
            with self.assertRaises(PermissionDenied):
                follow("synthetic", "synthetic")
            self.assertEqual([call.args[0] for call in sleep.call_args_list], [60, 60, 120, 60])

    def test_relay_survives_authorized_pause_and_stops_on_disconnect(self):
        from django.conf import settings
        from .inbox_publish import follow
        self.bind()
        self.send(ONE)
        self.tick()
        accepted = self.source()["success"]
        self.change("pause")
        directory = settings.STATE / "delivery"
        directory.mkdir(mode=0o700)
        (directory / "2.csv").write_bytes(TWO)
        sleeps = []

        def step(seconds):
            sleeps.append(seconds)
            if len(sleeps) == 1:
                self.assertEqual(self.stored().sequence, 1)
                with self.assertRaises(PermissionDenied) as err:
                    inbox.next_sequence(self.key[:-2] + "!!")
                self.assertNotIsInstance(err.exception, inbox.Suspended)
                self.assertEqual(self.change("resume")["status"], "resumed")
                self.assertEqual(self.source()["success"], accepted)
            elif len(sleeps) == 2:
                self.assertEqual(self.stored().sequence, 2)
                self.tick()
                self.assertEqual(watch.read(self.a)["result"]["used"], "$182,000")
                self.change("disconnect")
            else:
                self.fail("Relay did not stop")

        with patch("enterprise.ingest.timezone.now", return_value=self.now), patch("enterprise.retention.check"), \
                patch("enterprise.inbox_publish.time.sleep", side_effect=step), patch("builtins.print"):
            with self.assertRaises(PermissionDenied):
                follow(directory, self.key)
        self.assertEqual(sleeps, [60, 60])

    def test_issued_outlook_to_invoice_through_automated_correction(self):
        """April 2026, uniform USD 8k/day. Independent final meter 239600, bill 242000."""
        from pilot import finance
        from .close_math import HEADER
        self.bind()
        client = self.signed_in(self.a)
        dates = [f"2026-04-{day:02d}" for day in range(1, 31)]

        def file(values):
            return ("date,scope,unit,amount\n" + "".join(
                f"{day},Northstar / production,USD,{value}\n"
                for day, value in zip(dates, values))).encode()

        self.send(file([8000] * 14))
        self.tick()
        issued = watch.read(self.a)
        self.assertEqual(issued["result"]["outlook"], "$240,000")
        watch.change(self.a, issued["version"], "note", dict(note="Review the next run", decision="plan"),
                     now=self.now + timedelta(minutes=1))
        self.now += timedelta(days=16)
        meter = [7600] + [8000] * 29
        self.send(file(meter), 2)
        self.tick()
        self.assertTrue(self.source()["corrected"])
        self.assertEqual(watch.read(self.a)["rows"], issued["rows"])
        self.change("accept", corrected="yes")
        self.assertEqual(watch.read(self.a)["result"]["used"], "$239,600")

        billed = [7600] + [8000] * 28 + [10400]
        raw = "date,provider,amount,currency\n" + "".join(
            f"{day},Pine,{value},USD\n" for day, value in zip(dates, billed)) + ",Total,242000,USD\n"
        self.a.workspace.refresh_from_db()
        invoice = store.save(self.a, self.a.workspace.generation, finance.parse(raw.encode(), "csv"))

        def evidence(kind, provider, values):
            return HEADER + "\n" + "".join(
                f"{kind},{kind}47,Northstar,production,2026-04-01,2026-04-30,USD,service,{day},{provider},R{i},{value}\n"
                for i, (day, value) in enumerate(zip(dates, values), 1))

        path = "/budget/close/"
        with patch("enterprise.close_review.timezone.now", return_value=self.now):
            token = client.get(path).context["token"]
            response = client.post(path, dict(token=token, bill=invoice.pk, action="bind", confirm="yes",
                statement=evidence("statement", "Pine", billed), usage=evidence("usage", "ALL", meter)))
            self.assertEqual(response.status_code, 302)
            page = client.get(path)
            for label in ("+2,400 unexplained", "Review the next run", f"revision {issued['version']}",
                          "$240,000", "$400 below"):
                self.assertContains(page, label)
            report = client.post(path, dict(token=page.context["token"], action="export"))
            self.assertContains(report, "Statement minus usage · USD +2400")
