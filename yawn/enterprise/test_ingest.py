"""Two isolated businesses, real files, real worker and PostgreSQL policies."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import connections, transaction

from pilot import store
from . import ingest, jobs, ops, watch
from .models import Audit, Membership, UsageSource
from .test_ops import Rehearsal
from .watch_input import sample_policy


HEADER = b"date,scope,unit,amount\n"
ONE = HEADER + b"2026-04-01,Northstar / production,USD,92000.00\n"
TWO = ONE + b"2026-04-02,Northstar / production,USD,90000\n"
CORRECTION = TWO.replace(b"92000.00", b"20000")


class SourceFixture(Rehearsal):
    def setUp(self):
        super().setUp()
        self.a, self.b = self.owner("Northstar"), self.owner("West")
        self.now = datetime(2026, 4, 15, 9, tzinfo=timezone.utc)
        self.policy = sample_policy(self.now.date()) | {"synthetic": False}
        self.budget = watch.change(self.a, 0, "save", self.policy, now=self.now)

    def source(self):
        return ingest.read(self.a, now=self.now)

    def change(self, action, **data):
        return ingest.change(self.a, watch.read(self.a)["version"], self.source()["version"],
                             action, data, now=self.now)

    def connect(self, automatic="yes", kind="csv"):
        connected = self.change("connect", complete="yes", automatic=automatic, kind=kind)
        self.path = Path(connected["path"])
        return connected

    def publish(self, raw):
        partial = self.path.with_suffix(".tmp")
        partial.write_bytes(raw)
        partial.replace(self.path)


class Source(SourceFixture):
    def test_worker_incremental_warning_and_reconciliation(self):
        self.connect()
        self.publish(ONE)
        with patch("enterprise.ingest.timezone.now", return_value=self.now):
            self.assertTrue(jobs.work_once())
            self.assertFalse(jobs.work_once())
        first = watch.read(self.a)
        self.assertEqual(first["result"]["used"], "$92,000")
        self.assertEqual(first["provenance"]["digest"], sha256(ONE).hexdigest())
        self.assertTrue(first["provenance"]["automatic"])
        self.publish(ONE.replace(b"92000.00", b"92000"))
        self.assertEqual(self.change("refresh")["status"], "duplicate")
        self.assertEqual(watch.read(self.a)["version"], first["version"])
        self.publish(TWO)
        self.now += timedelta(minutes=1)
        self.assertTrue(ingest.tick(self.a, now=self.now))
        second = watch.read(self.a)
        self.assertEqual(second["result"]["used"], "$182,000")
        self.assertTrue(second["notice"])
        self.publish(CORRECTION)
        pending = self.change("refresh")
        self.assertTrue(pending["corrected"])
        self.assertEqual(pending["status"], "review")
        with self.assertRaises(ValueError):
            self.change("accept")
        self.assertEqual(watch.read(self.a)["version"], second["version"])
        self.change("accept", corrected="yes")
        final = watch.read(self.a)
        self.assertIn("Corrected", final["notice"])
        self.assertEqual(final["result"]["used"], "$110,000")
        self.assertFalse(final["provenance"]["automatic"])
        self.assertTrue(final["provenance"]["corrected"])
        self.assertEqual(final["history"][1]["provenance"], second["provenance"])
        self.assertEqual(self.source()["history"][0]["revision"], final["version"])
        self.assertTrue(ingest.read(self.a, now=self.now + timedelta(minutes=3))["warning"])

    def test_cost_pages_wait_for_complete_pagination(self):
        self.connect(kind="json")
        start = int(datetime(2026, 4, 1, tzinfo=timezone.utc).timestamp())

        def page(i, amount):
            cost = dict(object="organization.costs.result", project_id=None, line_item=None,
                        amount=dict(currency="usd", value=amount))
            day = start + i * 86400
            item = dict(object="bucket", start_time=day, end_time=day + 86400, results=[cost])
            return dict(page="next" if i else None, response=dict(object="page", data=[item],
                        has_more=not i, next_page=None if i else "next"))

        export = dict(start_time=start, end_time=start + 172800, scope=self.policy["scope"],
                      pages=[page(0, 4500)])
        self.publish(json.dumps(export).encode())
        self.assertTrue(ingest.tick(self.a, now=self.now))
        self.assertEqual(self.source()["status"], "held")
        self.assertFalse(self.source()["cursor"])
        self.assertFalse(watch.read(self.a)["rows"])
        export["pages"].append(page(1, 1900))
        self.publish(json.dumps(export).encode())
        self.assertTrue(ingest.tick(self.a, now=self.now + timedelta(minutes=1)))
        self.assertEqual(self.source()["cursor"], "2026-04-02")
        state = watch.read(self.a)
        self.assertEqual(state["rows"], [["2026-04-01", "4500"], ["2026-04-02", "1900"]])
        self.assertEqual(state["provenance"]["kind"], "json")
        self.assertEqual(state["result"]["used"], "$6,400")

    def test_review_binds_the_file_and_rejection_does_not_publish(self):
        with self.assertRaises(ValueError):
            self.change("connect", kind="csv")
        self.connect("no")
        self.publish(ONE)
        pending = self.change("refresh")
        self.assertTrue(pending["pending"])
        self.publish(TWO)
        with self.assertRaises(store.Conflict):
            self.change("accept")
        self.change("refresh")
        with self.assertRaises(store.Conflict):
            ingest.change(self.a, self.budget["version"], pending["version"], "accept", {})
        self.change("reject")
        self.assertEqual(self.change("refresh")["status"], "held")
        self.assertFalse(watch.read(self.a)["rows"])
        self.publish(ONE)
        self.change("refresh")
        self.assertEqual(self.change("accept")["cursor"], "2026-04-01")
        with self.assertRaises(ValueError):
            watch.change(self.a, watch.read(self.a)["version"], "import", dict(rows=[]))

    def test_invalid_snapshots_do_not_advance_or_replace(self):
        self.connect()
        self.publish(TWO)
        original = self.change("refresh")
        revision = watch.read(self.a)["version"]
        for raw in (ONE, TWO[:-1], TWO.replace(b"USD", b"credits"), TWO.replace(b"02,", b"01,"),
                    TWO.replace(b"02,", b"16,"), TWO.replace(b"90000", b"-1"),
                    TWO.replace(b"Northstar", b"private"), TWO.replace(b"90000", b"1.234"),
                    b"x" * 65537):
            self.publish(raw)
            state = self.change("refresh")
            self.assertEqual(state["status"], "held")
            self.assertNotIn("private", str(state["history"]))
            self.assertEqual(state["success"], original["success"])
            self.assertEqual(state["cursor"], "2026-04-02")
            self.assertEqual(watch.read(self.a)["version"], revision)
        self.assertFalse(Audit.objects.filter(action__icontains="private").exists())

    def test_only_one_regular_private_file_is_read(self):
        self.connect()
        self.assertEqual(self.change("refresh")["status"], "waiting")
        other = self.path.parent.parent / "other"
        other.write_bytes(ONE)
        for create in (lambda: self.path.symlink_to(other), lambda: os.link(other, self.path),
                       lambda: os.mkfifo(self.path)):
            create()
            self.assertEqual(self.change("refresh")["status"], "retry")
            self.path.unlink()
        self.assertFalse(watch.read(self.a)["rows"])
        self.publish(ONE)
        self.assertEqual(self.change("refresh")["status"], "accepted")

    def test_retry_rollback_two_workers_and_stable_history(self):
        self.connect()
        self.publish(ONE)
        publish = watch.change

        def interrupted(*args, **kwargs):
            publish(*args, **kwargs)
            raise OSError("private")

        with patch.object(watch, "change", side_effect=interrupted):
            self.assertTrue(ingest.tick(self.a, now=self.now))
        self.assertFalse(watch.read(self.a)["rows"])
        self.assertFalse(ingest.tick(self.a, now=self.now))
        start = Barrier(2)

        def worker():
            try:
                start.wait(timeout=5)
                return ingest.tick(self.a, now=self.now + timedelta(minutes=1))
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(worker) for _ in range(2)]
            self.assertEqual(sorted(r.result(timeout=15) for r in results), [False, True])
        self.assertEqual(len(watch.read(self.a)["history"]), 2)
        self.assertEqual(self.change("refresh")["history"], self.change("refresh")["history"])

    def test_scope_revocation_pause_disconnect_and_erase(self):
        connected = self.connect()
        self.publish(ONE)
        self.assertFalse(ingest.read(self.b)["connected"])
        self.assertFalse(UsageSource.objects.exists())
        with transaction.atomic():
            store._workspace(self.b)
            self.assertFalse(UsageSource.objects.exists())
        reviewer = Membership.objects.create(workspace=self.a.workspace, role="reviewer",
                                             user=User.objects.create_user("Read"))
        self.assertFalse(ingest.read(reviewer)["path"])
        with self.assertRaises(PermissionDenied):
            ingest.change(reviewer, self.budget["version"], connected["version"], "refresh", {})
        with transaction.atomic():
            store._workspace(reviewer)
            self.assertEqual(UsageSource.objects.all().delete()[0], 0)
        Membership.objects.filter(pk=reviewer.pk).delete()
        with self.assertRaises(PermissionDenied):
            ingest.read(reviewer)
        self.change("pause")
        self.assertFalse(ingest.tick(self.a, now=self.now))
        self.change("resume")
        ops.set_pause(True)
        self.assertFalse(ingest.tick(self.a, now=self.now))
        ops.set_pause(False)
        self.change("disconnect")
        self.assertFalse(ingest.tick(self.a, now=self.now))
        prior = self.path
        self.connect()
        self.assertNotEqual(self.path, prior)
        self.assertEqual(self.change("refresh")["status"], "waiting")
        self.publish(TWO)
        store.erase(self.a, 0)
        self.assertFalse(ingest.tick(self.a, now=self.now + timedelta(days=1)))
        self.assertFalse(self.source()["connected"])
        self.assertFalse(watch.read(self.a)["history"])

    def test_independent_cycle_and_budget_pauses(self):
        self.connect()
        self.publish(ONE)
        paused = watch.change(self.a, self.budget["version"], "pause", {}, now=self.now)
        self.assertIsNone(self.source()["due"])
        self.assertFalse(ingest.tick(self.a, now=self.now))
        other = self.policy | dict(scope="West", kind="credits")
        state = watch.change(self.b, 0, "save", other, now=self.now)
        values = dict(kind="json", complete="yes", automatic="yes")
        with self.assertRaises(ValueError):
            ingest.change(self.b, state["version"], 0, "connect", values, now=self.now)
        binding = ingest.change(self.b, state["version"], 0, "connect", values | {"kind": "csv"}, now=self.now)
        self.assertNotEqual(Path(binding["path"]), self.path)
        Path(binding["path"]).write_bytes(HEADER + b"2026-04-01,West,credits,1.012345\n")
        self.assertTrue(ingest.tick(self.b, now=self.now))
        self.assertFalse(watch.read(self.a)["rows"])
        watch.change(self.a, paused["version"], "resume", {}, now=self.now)
        self.assertTrue(ingest.tick(self.a, now=self.now))
        self.assertEqual(watch.read(self.b)["rows"], [["2026-04-01", "1.012345"]])
        self.assertEqual(watch.read(self.a)["rows"], [["2026-04-01", "92000"]])

    def test_cycle_retirement_and_ownership_transfer_retire_source(self):
        self.connect()
        self.publish(ONE)
        archived = watch.change(self.a, self.budget["version"], "archive", {}, now=self.now)
        self.assertFalse(self.source()["connected"])
        watch.change(self.a, archived["version"], "save", self.policy, now=self.now)
        self.connect()
        reviewer = Membership.objects.create(workspace=self.a.workspace, role="reviewer",
                                             user=User.objects.create_user("New"))
        owner = self.signed_in(self.a)
        self.assertContains(owner.get("/team/"), "Scheduled imports and alert delivery disconnect")
        response = owner.post("/team/", dict(action="transfer", membership=reviewer.pk,
                                                              workspace=self.a.workspace_id, confirm="yes"))
        self.assertEqual(response.status_code, 302)
        self.assertContains(owner.get("/"), "Ask the new owner to reconnect")
        self.assertFalse(ingest.read(reviewer)["connected"])
        with self.assertRaises(PermissionDenied):
            ingest.tick(self.a)

    def test_reconcile_corrections_after_recorded_close(self):
        """Post-hoc extension only. Do not change original blind results."""
        from datetime import date
        from evaluation.validation78.generate78 import case, snapshots

        for seed, year, family, i, provisional, final in [
            (19283232, 2027, "weekdays", 28, 1316, 998),
            (91017882, 2028, "ramp", 44, 3740268, 2990568),
            (91017882, 2028, "ramp", 42, 14532, 11250),
        ]:
            record = case(seed, i, family, date(year, 1, 1))
            start = date.fromisoformat(record["start"])
            day, shown = list(snapshots(record))[-1]
            self.assertEqual((day, sum(shown), sum(record["cents"])), (14, provisional, final))
            self.assertEqual(record["correction"][1], 15)
            self.now = datetime.combine(start + timedelta(days=day), self.now.timetz())

            def usd(cents):
                return f"{cents//100}.{cents%100:02d}"

            def export(values):
                return HEADER + "".join(
                    f"{start + timedelta(days=n)},Northstar / production,USD,{usd(value)}\n"
                    for n, value in enumerate(values)).encode()

            watch.change(self.a, watch.read(self.a)["version"], "archive", {}, now=self.now)
            terms = self.policy | dict(start=str(start), end=str(start + timedelta(days=13)),
                                       threshold=record["threshold"], limit=usd(record["cap"]))
            watch.change(self.a, watch.read(self.a)["version"], "save", terms, now=self.now)
            self.connect()
            self.publish(export(shown))
            self.assertTrue(ingest.tick(self.a, now=self.now))
            before = watch.read(self.a)
            self.assertEqual(before["result"]["status"], "closed")
            self.assertTrue(before["result"]["crossing"])
            self.now += timedelta(days=1)
            self.publish(export(record["cents"]))
            self.assertTrue(ingest.tick(self.a, now=self.now))
            self.assertTrue(self.source()["corrected"])
            self.assertEqual(watch.read(self.a)["version"], before["version"])
            self.change("accept", corrected="yes")
            after = watch.read(self.a)
            self.assertEqual(after["result"]["status"], "closed")
            self.assertFalse(after["result"]["crossing"])
            self.assertEqual(after["history"][1]["rows"], before["rows"])
            self.assertEqual(after["provenance"]["digest"], sha256(export(record["cents"])).hexdigest())
            self.assertEqual(self.change("refresh")["status"], "duplicate")

    def test_validation_hold_breaks_retry_streak(self):
        self.connect()
        self.publish(ONE)
        self.change("refresh")
        self.path.unlink()
        for delay in (1, 2, 4, 8, 16, 32, 60):
            self.assertEqual(self.change("refresh")["due"], self.now + timedelta(minutes=delay))
        self.publish(ONE[:-1])
        self.assertEqual(self.change("refresh")["status"], "held")
        self.path.unlink()
        self.assertEqual(self.change("refresh")["due"], self.now + timedelta(minutes=1))
        self.assertEqual(watch.read(self.a)["result"]["used"], "$92,000")

    def test_rejection_survives_retry_pause_and_history_rotation(self):
        self.connect()
        self.publish(TWO)
        self.change("refresh")
        accepted = watch.read(self.a)["version"]
        self.publish(CORRECTION)
        self.change("refresh")
        self.change("reject")
        self.path.unlink()
        self.assertEqual(self.change("refresh")["status"], "retry")
        for _ in range(11):
            self.change("pause")
            self.change("resume")
        self.publish(CORRECTION.replace(b"20000", b"20000.00"))
        self.assertTrue(ingest.tick(self.a, now=self.now))
        source = self.source()
        self.assertEqual(source["detail"], ingest.REJECTED)
        self.assertFalse(source["pending"])
        self.assertEqual(self.change("refresh")["version"], source["version"])
        self.assertEqual(watch.read(self.a)["version"], accepted)
        self.publish(CORRECTION.replace(b"20000", b"21000"))
        self.assertEqual(self.change("refresh")["status"], "review")
        self.change("accept", corrected="yes")
        self.publish(CORRECTION)
        self.assertEqual(self.change("refresh")["status"], "review")

    def test_reconsideration_requires_the_same_snapshot_and_another_approval(self):
        self.connect()
        self.publish(TWO)
        self.change("refresh")
        accepted = watch.read(self.a)["version"]
        self.publish(CORRECTION)
        self.change("refresh")
        self.assertTrue(self.change("reject")["rejected"])
        self.publish(CORRECTION.replace(b"20000", b"21000"))
        with self.assertRaises(store.Conflict):
            self.change("reconsider")
        self.publish(CORRECTION)
        review = self.change("reconsider")
        self.assertEqual(review["status"], "review")
        self.assertEqual(self.change("refresh")["version"], review["version"])
        with self.assertRaises(ValueError):
            self.change("accept")
        self.assertEqual(watch.read(self.a)["version"], accepted)
        self.change("accept", corrected="yes")
        self.assertEqual(watch.read(self.a)["result"]["used"], "$110,000")
