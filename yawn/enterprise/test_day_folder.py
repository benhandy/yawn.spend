"""An owner elects automatic new days. Earlier charges always require a decision."""
from datetime import timedelta
from unittest.mock import patch

from pilot import store
from . import ingest, test_ingest, watch


class Journal(test_ingest.SourceFixture):
    def put(self, n, amount, scope="Northstar / production"):
        day = f"2026-04-{n:02d}"
        path = self.path / (day + ".csv")
        temp = self.path / ".publish-example"
        temp.write_bytes(test_ingest.HEADER + f"{day},{scope},USD,{amount}\n".encode())
        temp.replace(path)
        return path

    def test_gap_recovery_correction_and_lost_file(self):
        self.connect(kind="days")
        self.put(1, "92000")
        self.assertTrue(ingest.tick(self.a, now=self.now))
        first = watch.read(self.a)
        self.put(3, "100")
        self.assertIn("04-02.csv", self.change("refresh")["warning"])
        self.assertEqual(watch.read(self.a)["version"], first["version"])
        self.put(2, "90000")
        self.assertTrue(ingest.tick(self.a, now=self.now+timedelta(hours=2)))
        accepted = watch.read(self.a)
        self.assertEqual(accepted["result"]["used"], "$182,100")
        self.assertEqual(self.change("refresh")["status"], "duplicate")
        self.assertEqual(watch.read(self.a)["version"], accepted["version"])
        self.put(1, "20000")
        self.assertTrue(self.change("refresh")["corrected"])
        self.put(1, "20500")
        with self.assertRaises(store.Conflict):
            self.change("accept", corrected="yes")
        self.change("refresh")
        with self.assertRaises(ValueError):
            self.change("accept")
        self.change("accept", corrected="yes")
        self.assertEqual(watch.read(self.a)["result"]["used"], "$110,600")
        (self.path / "2026-04-02.csv").unlink()
        self.assertEqual(self.change("refresh")["status"], "held")
        self.assertEqual(len(watch.read(self.a)["rows"]), 3)
        self.assertFalse(ingest.read(self.b)["connected"])

    def test_file_boundaries_and_recovery(self):
        self.connect(kind="days")
        path = self.put(1, "200", "Other")
        self.assertEqual(self.change("refresh")["status"], "held")
        path.write_bytes(test_ingest.TWO)
        self.assertEqual(self.change("refresh")["status"], "held")
        path.unlink()
        path.symlink_to(self.path / "missing.csv")
        self.assertEqual(self.change("refresh")["status"], "retry")
        path.unlink()
        self.put(1, "0")
        with patch("enterprise.day_folder._stamp", side_effect=[0,1,1,2]):
            self.assertEqual(self.change("refresh")["status"], "retry")
        self.assertFalse(watch.read(self.a)["rows"])
        self.assertEqual(self.change("refresh")["status"], "accepted")
        self.assertEqual(watch.read(self.a)["rows"], [["2026-04-01","0"]])
        self.change("disconnect")
        self.assertFalse(ingest.tick(self.a, now=self.now+timedelta(days=1)))
        self.assertTrue(path.exists())

    def test_publish_dated_and_review(self):
        self.connect(automatic="", kind="days")
        self.put(1, "92000")
        self.assertEqual(self.change("refresh")["status"], "review")
        self.assertFalse(watch.read(self.a)["rows"])
        self.change("accept")
        self.assertEqual(watch.read(self.a)["provenance"]["kind"], "days")

    def test_owner_sees_next_missing_day_without_exposing_destination(self):
        from django.contrib.auth.models import User
        from .models import Membership

        owner = self.signed_in(self.a)
        self.assertContains(owner.get("/"), "Schedule updates")
        self.connect(kind="days")
        self.put(1, "100")
        self.put(3, "50")
        self.change("refresh")
        reader = Membership.objects.create(workspace=self.a.workspace, role="reviewer",
                                           user=User.objects.create_user("Journal reviewer"))
        with patch("enterprise.monitor.timezone.now", return_value=self.now):
            self.assertContains(owner.get("/"), "Replacement held")
            page = owner.get("/budget/")
            self.assertContains(page, "2026-04-02.csv")
            self.assertNotContains(page, "Publish 2026-04-01.csv")
            self.assertContains(page, "Fix the file issue above")
            self.assertContains(page, str(self.path))
            page = self.signed_in(reader).get("/budget/")
            self.assertNotContains(page, str(self.path))
            self.assertNotContains(page, "source-refresh")
            self.assertContains(page, "Ask the owner")
