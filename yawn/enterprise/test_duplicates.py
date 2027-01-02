from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from django.db import transaction

from pilot import finance, store
from . import duplicates, jobs, parser
from .test_ops import Rehearsal


def raw(name):
    return (settings.ROOT / "evaluation/duplicates" / (name + ".csv")).read_bytes()


class Correction(Rehearsal):
    def setUp(self):
        super().setUp()
        self.member = self.owner("First")
        self.client = self.signed_in(self.member)
        self.baseline = store.save(self.member, 0, finance.parse(raw("baseline"), "csv"))
        self.source = jobs.enqueue(self.member, 1, raw("ambiguous"), "csv")
        jobs.work_once()
        self.url = f"/imports/{self.source.pk}/"

    def attempt(self, decision, data):
        child = jobs.enqueue(self.member, 1, data, "csv", request_id=str(uuid4()),
                             repair=(str(self.source.pk), decision))
        jobs.work_once()
        return jobs.lookup(self.member, child.pk)

    def test_resume_is_current_scoped_and_temporary(self):
        page = self.client.get("/")
        self.assertContains(page, "USD · 3 complete days")
        self.assertContains(page, "Resume CSV check")
        self.assertContains(self.client.get(self.url), "What to ask billing")
        self.assertNotContains(self.signed_in(self.owner("Other")).get("/"), "Resume CSV check")
        item = jobs.recent(self.member)[0]
        self.assertIn("payload", item.get_deferred_fields())
        self.assertTrue(item.repairable)
        jobs.accept(self.member, self.attempt("single", raw("corrected")).pk)
        self.assertNotContains(self.client.get("/"), "Resume CSV check")

    def test_decisions_cannot_override_checked_data(self):
        self.assertContains(self.client.get(self.url), "One charge or two?")
        held = jobs.lookup(self.member, self.source.pk)
        self.assertNotIn(b"Pine", bytes(held.payload))
        with self.assertRaises(store.Conflict):
            jobs.accept(self.member, held.pk)
        for decision, data in [
            ("single", raw("consolidated")), ("separate", raw("corrected")),
            ("separate", raw("wrong-total")), ("single", raw("ambiguous")),
            ("single", raw("corrected").split(b",Total")[0]),
            ("single", raw("corrected").replace(b"Bay", b"Other")),
            ("single", raw("corrected").replace(b"USD", b"GBP")),
            ("single", raw("corrected").replace(b"10.00", b"10.000000000001", 1)
             .replace(b"32.25", b"32.250000000001")),
        ]:
            with self.subTest(data=data, choice=decision):
                job = self.attempt(decision, data)
                self.assertEqual(job.state, "held")
                self.assertFalse(job.payload)
                with self.assertRaises(store.Conflict):
                    jobs.accept(self.member, job.pk)
        self.assertEqual(store.history(self.member), [self.baseline])

    def test_reordered_corrected_source_and_no_silent_provenance_loss(self):
        lines = raw("corrected").splitlines()
        lines[1], lines[2] = lines[2], lines[1]
        data = b"\n".join(lines)
        job = self.attempt("single", data)
        other = self.attempt("separate", raw("consolidated"))
        revision = jobs.accept(self.member, job.pk)
        self.assertEqual(revision.data["resolution"]["row"], 2)
        self.assertEqual(revision.data["total"], "32.25")
        with self.assertRaises(store.Conflict):
            jobs.accept(self.member, other.pk)
        repeat = jobs.enqueue(self.member, 2, data, "csv")
        jobs.work_once()
        self.assertEqual(jobs.lookup(self.member, repeat.pk).state, "duplicate")
        self.assertEqual(store.history(self.member)[0].pk, revision.pk)
        self.assertNotContains(self.client.get(self.url), "Check new export")

    def test_separate_and_bounded(self):
        self.assertEqual(self.signed_in(self.owner("Other")).get(self.url).status_code, 409)
        token = self.client.get(self.url).context["token"]
        fields = dict(token=token, file=SimpleUploadedFile("new.csv", raw("consolidated")),
                      decision="separate")
        self.assertContains(self.client.post("/preview/", fields), self.url, status_code=422)
        fields["file"].seek(0)
        pending = self.client.post("/preview/", fields | {"confirmed": "yes"})
        jobs.work_once()
        preview = self.client.get(pending.url)
        self.assertContains(preview, "44.50")
        self.assertContains(preview, "two separate charges")
        self.client.post("/save/", {"token": preview.context["token"], "scope": "yes"})
        home = self.client.get("/")
        self.assertEqual(home.context["result"]["change"], "+4.50")
        brief = self.client.get(home.context["brief_url"]).content.decode()
        self.assertIn("two separate charges combined at source", brief)
        self.assertNotIn("Pine", brief)

    def test_expiry_between_submit_and_publish(self):
        job = jobs.enqueue(self.member, 1, raw("corrected"), "csv", repair=(self.source.pk, "single"))
        self.source.created = timezone.now() - timedelta(minutes=16)
        with transaction.atomic():
            store._workspace(self.member, write=True)
            self.source.save(update_fields=["created"])
        jobs.work_once()
        self.assertEqual(jobs.lookup(self.member, job.pk).state, "held")
        self.assertEqual(self.client.get(self.url).status_code, 409)

    def test_original_control_cannot_be_discarded(self):
        with self.assertRaises(duplicates.Repeated) as held:
            parser.parse(raw("ambiguous") + b",Total,44.50,USD\n", "csv")
        with self.assertRaises(finance.Hold):
            duplicates.verify(finance.parse(raw("corrected"), "csv"), held.exception.case, "single")
        duplicates.verify(finance.parse(raw("consolidated"), "csv"), held.exception.case, "separate")

    def test_ambiguous_controls_and_precision(self):
        for content in [raw("ambiguous") + b",Total,99.00,USD\n",
                        raw("ambiguous").replace(b"12.25", b"0"),
                        raw("ambiguous") + b"2025-01-05,Pine,12.25,USD\n"]:
            with self.assertRaises(finance.Hold) as error:
                parser.parse(content, "csv")
            self.assertNotIsInstance(error.exception, duplicates.Repeated)
        with self.assertRaises(duplicates.Repeated) as held:
            parser.parse(raw("ambiguous").replace(b"12.25", b"0.000000000001"), "csv")
        data = finance.parse(raw("consolidated").replace(b"24.50", b"0.000000000002")
                             .replace(b"44.50", b"20.000000000002"), "csv")
        duplicates.verify(data, held.exception.case, "separate")
        self.assertEqual(data["total"], "20.000000000002")


class LateEvidence(Rehearsal):
    def test_separate_counterfactual_after_the_hold_expires(self):
        """Independent condition. A fictional ledger now confirms one Lark posting.

        Phase 5 withholds this evidence. This exercise does not change that score.
        """
        folder = settings.ROOT / "evaluation/cycles"
        owner = self.owner("Separate case with new evidence")
        first = finance.parse((folder / "opal-1.csv").read_bytes(), "csv")
        store.save(owner, 0, first)
        held = (folder / "opal-hold.csv").read_bytes()
        original = jobs.enqueue(owner, 1, held, "csv")
        jobs.work_once()
        self.assertEqual(jobs.lookup(owner, original.pk).state, "held")
        with transaction.atomic():
            store._workspace(owner, write=True)
            original.created = timezone.now() - timedelta(days=1)
            original.save(update_fields=["created"])
        corrected = (folder / "opal-2.csv").read_bytes()
        with self.assertRaises(store.Conflict):
            jobs.enqueue(owner, 1, corrected, "csv", repair=(original.pk, "single"))
        # A new source check must still compare the original disputed file.
        fresh = jobs.enqueue(owner, 1, held, "csv")
        jobs.work_once()
        pending = jobs.enqueue(owner, 1, corrected, "csv", repair=(fresh.pk, "single"))
        jobs.work_once()
        second = jobs.accept(owner, pending.pk)
        self.assertEqual(second.data["total"], "227.50")
        self.assertEqual(second.data["resolution"], dict(choice="single", first=13, second=14,
                                                          format="CSV", row=13))
        self.assertEqual(finance.review(first, second.data)["change"], "-12.50")
