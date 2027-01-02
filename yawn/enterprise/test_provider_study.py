"""Replay sealed inputs through the real owner/queue boundary, on disposable PostgreSQL."""
from django.core.files.uploadedfile import SimpleUploadedFile

from evaluation.score_blind import load
from pilot import store
from . import jobs
from .test_ops import Rehearsal


class ProviderStudy(Rehearsal):
    def test_discovery(self):
        self.panel("discovery")

    def test_holdout(self):
        self.panel("holdout")

    def panel(self, split):
        cases, _ = load(split, "provider_study")
        for case in cases:
            with self.subTest(case=case["id"]):
                self.replay(case)

    def replay(self, case):
        owner = self.owner(case["id"])
        client = self.signed_in(owner)
        prior = []
        for i, (ext, body) in enumerate(case["files"]):
            token = client.get("/").context["token"]
            upload = SimpleUploadedFile("daily." + ext, body)
            posted = client.post("/preview/", {"token": token, "file": upload})
            self.assertEqual(posted.status_code, 302)
            self.assertTrue(jobs.work_once())
            page = client.get(posted.url)
            self.assertEqual(page.status_code, 200)
            job = page.context["job"]
            self.assertEqual(store.history(owner), prior)
            if case["expected"] == "hold" and i == len(case["files"]) - 1:
                self.assertEqual(job.state, "held", job.message)
                with self.assertRaises(store.Conflict):
                    jobs.accept(owner, job.pk)
                self.assertEqual(store.history(owner), prior)
                return

            self.assertEqual(job.state, "ready", job.message)
            save = dict(token=page.context["token"])
            self.assertEqual(client.post("/save/", save).status_code, 422)
            self.assertEqual(store.history(owner), prior)
            if i and case.get("scope_unconfirmed"):
                self.assertFalse(page.context["replacing"])
                self.assertEqual(client.post("/save/", save | {"scope": "no"}).status_code, 422)
                self.assertEqual(store.history(owner), prior)
                jobs.cancel(owner, job.pk)
                return
            self.assertEqual(client.post("/save/", save | {"scope": "yes"}).status_code, 302)
            prior = store.history(owner)
            self.assertEqual(len(prior), i + 1)
            saved = client.get("/")
            self.assertEqual(client.get(saved.context["brief_url"]).status_code, 200)
