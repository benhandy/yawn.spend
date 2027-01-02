"""Synthetic retry, not a human success rate. Originals and fixed replacements stay separate."""
from datetime import date, timedelta
from hashlib import sha256

from django.core.files.uploadedfile import SimpleUploadedFile

from enterprise import jobs, watch
from enterprise.test_ops import Rehearsal
from pilot import store
from .panel import cases


class Retry(Rehearsal):
    def test_daily_replacement_and_originals(self):
        held = accepted = 0
        for split in ("main", "holdout"):
            for i, case in enumerate(cases(split)):
                if case.kind != "daily":
                    continue
                seat = self.owner(split+str(i))
                client = self.signed_in(seat)
                form = dict(case.policy, token=client.get("/").context["start_ticket"], action="start-daily",
                            limit="180000", interval=60, threshold=90, freshness=0, lead_days=3,
                            agree="on", complete="yes")
                raw, expected = case.raw, case.expected
                upload = SimpleUploadedFile("daily.csv", raw)
                result = client.post("/budget/", dict(form, daily=upload))
                if expected is None:
                    self.assertContains(result, "Nothing saved", status_code=422, msg_prefix=case.id)
                    self.assertFalse(watch.read(seat)["version"])
                    # A separate complete source from the panel's fictional issuer.
                    # Never guess missing values from the submitted file.
                    p = case.policy
                    expected = [[str(date.fromisoformat(p["start"])+timedelta(days=n)), "4"] for n in range(3)]
                    rows = "".join(f"{day},{p['scope']},{p['kind']},4\n" for day, _ in expected)
                    raw = ("date,scope,unit,amount\n"+rows).encode()
                    retry = dict(form, token=result.context["token"], daily=SimpleUploadedFile("new.csv", raw))
                    result = client.post("/budget/", retry)
                    held += 1
                else:
                    accepted += 1
                self.assertEqual(result.status_code, 302, case.id)
                saved = watch.read(seat)
                self.assertEqual(saved["rows"], expected, case.id)
                self.assertEqual(saved["file_digest"], sha256(raw).hexdigest())
        self.assertEqual((accepted, held), (50, 91))

    def test_bill_replacement_through_worker(self):
        held = 0
        for split in ("main", "holdout"):
            bills = [c for c in cases(split) if c.kind == "bill"]
            corrected = next(c for c in bills if c.id == split+"-bill-checked")
            for case in bills:
                if case.expected is None:
                    owner = self.owner(case.id)
                    job = jobs.enqueue(owner, 0, case.raw, "csv")
                    self.assertTrue(jobs.work_once())
                    self.assertEqual(jobs.lookup(owner, job.pk).state, "held", case.id)
                    self.assertFalse(store.history(owner))
                    clean = jobs.enqueue(owner, 0, corrected.raw, "csv")
                    self.assertTrue(jobs.work_once())
                    jobs.accept(owner, clean.pk)
                    self.assertEqual(store.history(owner)[0].data, corrected.expected)
                    held += 1
        self.assertEqual(held, 14)
