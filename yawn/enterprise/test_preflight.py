"""The worker must reject a misleading pair even without the browser check."""
from django.core.files.uploadedfile import SimpleUploadedFile
from pilot import store
from . import jobs
from .test_duplicates import raw
from .test_ops import Rehearsal


class PairedPreview(Rehearsal):
    def setUp(self):
        super().setUp()
        self.member = self.owner("First")
        self.client = self.signed_in(self.member)

    def send(self, original, fresh, choice="single", **changes):
        fields = dict(token=self.client.get("/").context["token"], confirmed="yes",
                      source_bytes=str(len(original)), decision=choice,
                      file=SimpleUploadedFile("pair.csv", original + fresh))
        return self.client.post("/preview/", fields | changes)

    def test_confirm_scope_and_boundaries(self):
        for extra in [dict(confirmed=""), dict(source_bytes="0"), dict(source_bytes="999999"),
                      dict(source_bytes="-1"), dict(decision="guess"), dict(decision=["single", "separate"])]:
            response = self.send(raw("ambiguous"), raw("corrected"), **extra)
            self.assertEqual(response.status_code, 422)
        self.assertFalse(jobs.recent(self.member))

    def test_both_posting_counts_retain_provenance(self):
        for choice, fresh in [("single", "corrected"), ("separate", "consolidated")]:
            response = self.send(raw("ambiguous"), raw(fresh), choice)
            self.assertEqual(response.status_code, 302)
            job = jobs.recent(self.member)[0]
            self.assertNotIn(b"Pine", bytes(jobs.lookup(self.member, job.pk).payload))
            jobs.work_once()
            self.assertEqual(self.signed_in(self.owner(choice)).get(response.url).status_code, 409)
            data = jobs.result(self.member, job.pk)
            self.assertEqual(data["resolution"], dict(choice=choice, first=3, second=4, format="CSV", row=3))
            self.assertFalse(store.history(self.member))
            jobs.cancel(self.member, job.pk)

    def test_no_bypass_by_packing(self):
        held, clean = raw("ambiguous"), raw("corrected")
        for original, fresh in [(clean, clean), (held, held), (held, raw("consolidated")),
                                (held, raw("wrong-total")), (held, clean.split(b",Total")[0]),
                                (held, clean.replace(b"Bay", b"Other")),
                                (held + b",Total,44.50,USD\n", clean)]:
            self.assertEqual(self.send(original, fresh).status_code, 302)
            jobs.work_once()
            latest = jobs.recent(self.member)[0]
            self.assertEqual(latest.state, "held")
            self.assertFalse(jobs.lookup(self.member, latest.pk).payload)
            with self.assertRaises(store.Conflict):
                jobs.accept(self.member, latest.pk)
        self.assertFalse(store.history(self.member))
