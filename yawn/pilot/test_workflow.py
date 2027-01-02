"""HTTP contract with real sessions, synthetic bills and deterministic interleavings."""
from unittest.mock import patch

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase

from . import finance, store
from .models import Revision, Workspace
from .test_store import seat

FILES = settings.ROOT / "examples/pilot"


class Workflow(TestCase):
    @classmethod
    def setUpTestData(cls):
        a = Workspace.objects.create(name="Aster Studio")
        cls.owner = seat(a, "owner")
        cls.reviewer = seat(a, "reviewer")
        cls.birch = seat(Workspace.objects.create(name="Birch Works"), "owner")

    def setUp(self):
        self.client.force_login(self.owner.user)

    def preview(self, name="aster.csv", *, content=None, status=200):
        token = self.client.get("/").context["token"]
        file = SimpleUploadedFile(name, content or (FILES / name).read_bytes())
        response = self.client.post("/preview/", {"token": token, "file": file})
        self.assertEqual(response.status_code, status)
        return response

    def save(self, token, status=302):
        response = self.client.post("/save/", {"token": token, "scope": "yes"})
        self.assertEqual(response.status_code, status)

    def test_ambiguous_scope_keeps_preview_unsaved(self):
        token = self.preview().context["token"]
        for selection in (["no", "yes"], ["yes", "no"], ["yes", "yes"]):
            response = self.client.post("/save/", {"token": token, "scope": selection})
            self.assertEqual(response.status_code, 422)
            self.assertFalse(Revision.objects.exists())
        self.save(token)

    def test_checked_pair_reversed_and_redacted(self):
        self.save(self.preview("aster.xlsx").context["token"])
        self.save(self.preview().context["token"])
        self.assertContains(self.client.get("/"), "89.75")
        response = self.client.get("/brief/")
        for expected in ("USD +80.00", "161.25 → 261.25  (+100.00)", "source rows 3, 6",
                         "matches printed total on row 7", "payment status"):
            self.assertContains(response, expected)
        for label in ("Aster", "North", "South", "Harbor", "aster.xlsx"):
            self.assertNotContains(response, label)
        self.assertIn("no-store", response["Cache-Control"])

    def test_disagreement_and_failed_replacement(self):
        first = self.preview().context["token"]
        self.assertFalse(Revision.objects.exists())
        self.assertEqual(self.client.post("/save/", {"token": first}).status_code, 422)
        self.save(first)
        self.save(first)
        self.assertTrue(self.preview().context["duplicate"])
        original = Revision.objects.get()
        held = self.preview("disputed.csv", status=422)
        for expected in ("disagrees", "USD 522.01", "rows add to USD 522.00"):
            self.assertContains(held, expected, status_code=422)
        self.preview(content=(FILES / "aster.csv").read_bytes().replace(b"USD", b"GBP"), status=422)
        self.assertEqual(Revision.objects.get(), original)
        self.assertContains(self.client.get("/brief/"), "522.00")

    def test_download_refuses_to_substitute_newer_figures(self):
        self.save(self.preview().context["token"])
        self.save(self.preview("aster.xlsx").context["token"])
        reader = Client()
        reader.force_login(self.reviewer.user)
        link = reader.get("/").context["brief_url"]
        self.assertContains(reader.get(link), "USD +80.00")
        data = (FILES / "aster.csv").read_bytes()
        corrected = data.replace(b"150.00", b"151.00").replace(b"522.00", b"523.00")
        self.save(self.preview(content=corrected).context["token"])
        self.assertContains(reader.get(link), "Reload", status_code=409)
        self.assertContains(reader.get(reader.get("/").context["brief_url"]), "USD +79.00")

    def test_reviewers_read_but_cannot_change_anything(self):
        self.save(self.preview().context["token"])
        self.client.force_login(self.reviewer.user)
        for url in ("/", "/brief/", f"/period/{Revision.objects.get().pk}/"):
            self.assertContains(self.client.get(url), "522.00")
        self.assertNotContains(self.client.get("/"), "Preview export")
        self.assertEqual(self.client.get("/delete/").status_code, 403)
        for url in ("/preview/", "/save/", "/delete/"):
            self.assertEqual(self.client.post(url, {"confirm": "yes", "scope": "yes"}).status_code, 403)
        self.assertEqual(Revision.objects.count(), 1)

    def test_separate_sessions_and_businesses(self):
        token = self.preview().context["token"]
        another = Client()
        another.force_login(self.owner.user)
        self.assertEqual(another.post("/save/", {"token": token, "scope": "yes"}).status_code, 409)
        self.save(token)
        pk = Revision.objects.get().pk
        self.client.force_login(self.birch.user)
        self.save(token, 409)
        self.save(self.preview("birch.csv").context["token"])
        for url in ("/", "/brief/"):
            self.assertNotContains(self.client.get(url), "522.00")
            self.assertContains(self.client.get(url), "240.00")
        for url in (f"/period/{pk}/", f"/period/{pk}/brief/"):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.client.post("/logout/")
        for url in ("/", "/brief/", "/delete/", "/example.csv"):
            self.assertEqual(self.client.get(url).status_code, 302)

    def test_deletion_while_parsing_and_while_awaiting_save(self):
        self.save(self.preview().context["token"])
        pending = self.preview("aster.xlsx").context["token"]
        reviewed = self.client.get("/delete/").context["token"]
        self.assertEqual(self.client.post("/delete/", {"token": reviewed}).status_code, 422)
        parse = finance.parse

        def during_parse(*args):
            store.erase(self.owner, 1)
            return parse(*args)

        with patch.object(finance, "parse", side_effect=during_parse):
            self.preview("aster.xlsx", status=409)
        self.save(pending, 409)
        self.assertEqual(self.client.get("/brief/").status_code, 404)
        self.assertFalse(Revision.objects.exists())

    def test_two_previews_compete_and_stale_delete_is_rejected(self):
        self.save(self.preview().context["token"])
        old = Revision.objects.get().pk
        delete = self.client.get("/delete/").context["token"]
        data = (FILES / "aster.csv").read_bytes()
        tokens = [self.preview(content=data.replace(b"150.00", amount)
                               .replace(b"522.00", total)).context["token"]
                  for amount, total in ((b"149", b"521"), (b"151", b"523"))]
        self.save(tokens[1])
        self.save(tokens[0], 409)
        response = self.client.post("/delete/", {"token": delete, "confirm": "yes"})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.get(f"/period/{old}/").status_code, 404)
        self.assertContains(self.client.get("/brief/"), "523.00")
        self.assertEqual(Revision.objects.get().version, 2)

    def test_oversized_request_returns_to_workspace(self):
        response = self.client.post("/preview/", b"x" * 1_600_000, content_type="text/plain")
        self.assertContains(response, "Return to workspace", status_code=413)
        self.assertFalse(Revision.objects.exists())

    def test_required_form_checks(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner.user)
        self.assertEqual(client.post("/preview/").status_code, 403)
        self.save(self.client.get("/").context["token"], 409)
        with patch("django.core.signing.time.time", return_value=1):
            token = self.client.get("/").context["token"]
        self.assertEqual(self.client.post("/preview/", {"token": token}).status_code, 409)
