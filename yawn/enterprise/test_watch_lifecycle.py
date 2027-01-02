"""Exercise material transitions on PostgreSQL with a deterministic UTC clock."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import connections, transaction

from pilot import store
from . import jobs, retention, watch
from .models import BudgetEvent, BudgetWatch, Membership
from .test_ops import Rehearsal
from .watch_input import sample_policy, sample_rows


class Lifecycle(Rehearsal):
    def setUp(self):
        super().setUp()
        self.a, self.b = self.owner("Northstar"), self.owner("West")
        self.now = datetime(2026, 4, 15, 9, tzinfo=timezone.utc)
        self.policy = sample_policy(self.now.date())

    def change(self, state, action, payload=None, **kwargs):
        return watch.change(self.a, state["version"], action, payload or {}, now=self.now, **kwargs)

    def start(self, synthetic=True):
        return self.change({"version": 0}, "save", self.policy | {"synthetic": synthetic})

    def test_recovery_close_and_next_cycle_preserve_warning(self):
        state = self.start()
        self.assertEqual(state["result"]["status"], "projected")
        self.assertIn("$35,500", state["notice"])
        ack = self.change(state, "ack")
        note = self.change(ack, "note", {"note": "Review batch work on 22 April."})
        self.assertTrue(note["active"] and note["acknowledged"])
        self.assertEqual(note["version"], self.change(note, "run")["version"])
        self.assertFalse(watch.tick(self.a, now=self.now))
        with patch("enterprise.watch.timezone.now", return_value=self.now + timedelta(days=7)):
            self.assertTrue(jobs.work_once())
            self.assertFalse(jobs.work_once())
        later = watch.read(self.a)
        self.assertEqual(later["result"]["status"], "watch")
        self.assertFalse(later["active"])
        self.assertIn("Review updated", later["notice"])
        self.assertEqual(later["note"], note["note"])
        self.assertTrue(watch.tick(self.a, now=self.now + timedelta(days=16)))
        closed = watch.read(self.a)
        self.assertEqual(closed["result"]["used"], "$167,500")
        self.assertEqual(closed["result"]["status"], "closed")
        self.assertFalse(closed["due"])
        self.assertFalse(watch.tick(self.a, now=self.now + timedelta(days=17)))
        self.now += timedelta(days=30)
        archived = self.change(closed, "archive")
        new = self.change(archived, "save", sample_policy(self.now.date()))
        self.assertNotEqual(closed["policy"]["start"], new["policy"]["start"])
        self.assertEqual(new["history"][-1]["result"]["projected"], "$215,500")
        self.assertEqual(new["history"][-1]["rows"], state["rows"])
        summary = watch.read(self.a, history_limit=1)
        self.assertEqual(summary["history"], new["history"][:1])
        self.assertEqual(summary["version"], new["version"])
        self.assertFalse(new["note"])

    def test_correction_and_stale_evidence(self):
        state = self.start(synthetic=False)
        rows = sample_rows(self.policy, self.now.date())
        imported = self.change(state, "import", dict(rows=rows))
        duplicate = self.change(imported, "import", dict(rows=rows))
        self.assertEqual(duplicate["version"], imported["version"])
        corrected = rows[:-1] + [["2026-04-14", "6000"]]
        for bad in [dict(rows=rows[:-1]), dict(rows=corrected), dict(rows=rows + rows, corrected=True)]:
            with self.assertRaises(ValueError):
                self.change(imported, "import", bad)
        self.assertEqual(watch.read(self.a)["rows"], rows)
        current = self.change(imported, "import", dict(rows=corrected, corrected=True))
        self.assertIn("Corrected", current["notice"])
        self.assertEqual(current["history"][1]["rows"], rows)
        with self.assertRaises(ValueError):
            self.change(imported, "ack")
        self.assertTrue(watch.tick(self.a, now=self.now + timedelta(days=1)))
        stale = watch.read(self.a)
        self.assertEqual(stale["result"]["status"], "stale")
        self.assertFalse(stale["result"]["projected"])
        self.assertTrue(watch.tick(self.a, now=self.now + timedelta(days=2)))
        self.assertEqual(watch.read(self.a)["version"], stale["version"])

    def test_pause_policy_and_material_escalation(self):
        state = self.start()
        with self.assertRaises(ValueError):
            self.change(state, "import", {"rows": state["rows"]})
        with self.assertRaises(ValueError):
            self.change(state, "save", self.policy | {"scope": "B"})
        paused = self.change(state, "pause")
        self.assertFalse(paused["due"])
        self.assertFalse(watch.tick(self.a, now=self.now + timedelta(days=1)))
        active = self.change(paused, "resume")
        ack = self.change(active, "ack")
        changed = self.change(ack, "save", self.policy | {"limit": "150000"})
        self.assertFalse(changed["acknowledged"])
        self.assertIn("Risk increased", changed["notice"])
        self.assertEqual(changed["history"][1]["policy"]["limit"], "180000")

    def test_cost_repricing_and_missed_check_require_new_attention(self):
        state = self.start(synthetic=False)
        state = self.change(state, "import", {"rows": sample_rows(self.policy, self.now.date())})
        self.now += timedelta(minutes=3)
        with self.assertRaises(ValueError):
            self.change(state, "ack")
        refreshed = self.change(state, "run")
        ack = self.change(refreshed, "ack")
        changed = self.change(ack, "save", ack["policy"] | {"limit": "181000"})
        self.assertEqual(changed["result"]["risk_band"], ack["result"]["risk_band"])
        self.assertIn("Budget terms changed", changed["notice"])
        self.assertFalse(changed["acknowledged"])
        ack = self.change(changed, "ack")
        interval = self.change(ack, "save", ack["policy"] | {"interval": 1440})
        self.assertTrue(interval["acknowledged"])
        self.assertFalse(interval["notice"])
        self.now += timedelta(days=1)
        closed = self.change(interval, "archive")
        single = self.policy | {"start": "2026-04-15", "end": "2026-04-15", "synthetic": False}
        new = self.change(closed, "save", single)
        final = self.change(new, "import", {"rows": [["2026-04-15", "200000"]]})
        self.assertIn("Cycle closed", final["notice"])
        self.assertIn("$20,000 over", final["notice"])

    def test_retry_rollback_and_two_concurrent_workers(self):
        state = self.start()
        later = self.now + timedelta(days=7)
        with patch.object(watch.ops, "audit", side_effect=[OSError("private"), None]):
            self.assertTrue(watch.tick(self.a, now=later))
        failed = watch.read(self.a)
        self.assertEqual(failed["version"], state["version"])
        self.assertNotIn("private", failed["error"])
        self.assertIn("retry", failed["error"])
        self.assertFalse(watch.tick(self.a, now=later))
        barrier = Barrier(2)

        def run():
            try:
                barrier.wait(timeout=5)
                return watch.tick(self.a, now=later + timedelta(minutes=1))
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(run) for _ in range(2)]
            self.assertEqual(sorted(r.result(timeout=15) for r in results), [False, True])
        state = watch.read(self.a)
        self.assertFalse(state["error"])
        self.assertEqual(len(state["history"]), 2)

    def test_scope_revocation_and_delete_fence(self):
        state = self.start()
        self.assertFalse(watch.read(self.b)["history"])
        self.assertFalse(BudgetEvent.objects.exists())
        self.assertFalse(BudgetWatch.objects.exists())
        with transaction.atomic():
            store._workspace(self.b)
            self.assertFalse(BudgetEvent.objects.exists())
            self.assertEqual(BudgetWatch.objects.all().delete()[0], 0)
        reviewer = Membership.objects.create(workspace=self.a.workspace, role="reviewer",
                                             user=User.objects.create_user("Review"))
        view = watch.read(reviewer)
        self.assertEqual(view["result"], state["result"])
        self.assertFalse(view["history"][0]["notice"])
        with self.assertRaises(PermissionDenied):
            watch.change(reviewer, state["version"], "ack", {})
        with transaction.atomic():
            store._workspace(reviewer)
            self.assertEqual(BudgetWatch.objects.all().update(due=None), 0)
            self.assertEqual(BudgetEvent.objects.all().delete()[0], 0)
        Membership.objects.filter(pk=reviewer.pk).delete()
        with self.assertRaises(PermissionDenied):
            watch.read(reviewer)
        with transaction.atomic():
            signature = retention.closure_state(store._workspace(self.a, write=True))
        self.change(state, "ack")
        with transaction.atomic():
            self.assertNotEqual(signature, retention.closure_state(store._workspace(self.a, write=True)))
        store.erase(self.a, 0)
        self.assertFalse(watch.tick(self.a, now=self.now + timedelta(days=5)))
        self.assertFalse(watch.read(self.a)["history"])
        with self.assertRaises(ValueError):
            self.change(state, "run")

    def test_workload_close_uses_first_saved_assumption_even_after_withdrawal(self):
        from .issued import describe
        state = self.start(False)
        rows = sample_rows(self.policy, self.now.date())
        active = self.change(state, "import", {"rows": rows})
        marked = self.change(active, "workload", dict(reference="Batch A", day=rows[-1][0],
            status="finished", amount="3500", confirm=True))
        withdrawn = self.change(marked, "withdraw", dict(confirm=True))
        self.now += timedelta(days=16)
        final = sample_rows(self.policy, self.now.date())
        self.change(withdrawn, "import", {"rows": final})
        state = watch.read(self.a, include_issued=True)
        self.assertEqual(state["issued"]["assumption"]["version"], marked["version"])
        text = str(describe(state["issued"]))
        self.assertIn("Conditional close $207,500, absolute error $40,000", text)
        self.assertNotIn("what_if", state)
        final[-1][1] = "6000"
        self.change(state, "import", dict(rows=final, corrected=True))
        text = str(describe(watch.read(self.a, include_issued=True)["issued"]))
        self.assertIn("Conditional close $207,500, absolute error $39,000", text)
        self.assertIn("Conditional close $207,500, absolute error $40,000", text)
