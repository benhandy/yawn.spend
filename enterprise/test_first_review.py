from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile

from pilot import store
from . import jobs, retention
from .test_ops import Rehearsal


class FirstReview(Rehearsal):
    def test_example_is_read_only_and_outside_history(self):
        member = self.owner("Empty")
        client = self.signed_in(member)
        self.assertContains(client.get("/"), "Explore a worked example")
        page = client.get("/practice/")
        for value in ("522.00", "602.00", "189.75", "89.75", "+80.00"):
            self.assertContains(page, value)
        self.assertNotContains(page, "/save/")
        self.assertEqual(client.post("/practice/").status_code, 405)
        self.assertFalse(store.history(member))
        self.assertFalse(jobs.recent(member))

    def test_guided_preview_still_checks_source_and_generation(self):
        member = self.owner("Guide")
        client = self.signed_in(member)
        folder = settings.ROOT / "evaluation/cycles"
        for slug in ("reed", "lake"):
            held = (folder / f"{slug}-hold.csv").read_bytes()
            job = jobs.enqueue(member, 0, held, "csv")
            jobs.work_once()
            page = client.get(f"/imports/{job.pk}/")
            self.assertContains(page, "Preview fresh export")
            token = page.context["retry_token"]
            retry = self.submit(client, token, held)
            jobs.work_once()
            self.assertContains(client.get(retry.url), "Saved periods are unchanged")
            self.assertFalse(store.history(member))
        retention.initialize()
        deleted = client.post("/delete/", {"token": client.get("/delete/").context["token"], "confirm": "yes"})
        self.assertEqual(deleted.status_code, 302)
        result = client.post("/preview/", {"token": token, "file": SimpleUploadedFile("new.csv", held)})
        self.assertEqual(result.status_code, 409)
        self.assertFalse(jobs.recent(member))
