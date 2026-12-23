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
        for value in ("248,000", "312,000", "+64,000", "+78,000", "-9,000", "-5,000"):
            self.assertContains(page, value)
        self.assertNotContains(page, "/save/")
        pair = page.context["result"]["match"]
        self.assertEqual(pair["change"], "+18000.00")
        self.assertEqual([(r["number"], r["date"], r["provider"], r["amount"]) for r in pair["rows"]],
                         [(50, "2026-02-17", "South", "5200.00"), (50, "2026-03-17", "South", "23200.00")])
        for name in ("previous.csv", "current.xlsx", "next.csv"):
            download = client.get("/sample/" + name)
            self.assertEqual(b"".join(download.streaming_content),
                             (settings.ROOT / "examples/enterprise-v1" / name).read_bytes())
        self.assertEqual(client.get("/sample/README.md").status_code, 404)
        page = client.get("/practice/original/")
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
