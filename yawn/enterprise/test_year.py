"""Exercise the annual boundary through normal owner and reviewer endpoints."""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import User
from django.utils import timezone

from evaluation.year_close.fixtures import generate
from . import year
from .models import Audit, Membership
from .test_ops import Rehearsal
from .test_full import URL, post, save


class Year(Rehearsal):
    def setUp(self):
        super().setUp()
        self.s = self.owner("Long year")
        self.c = self.signed_in(self.s)
        self.peer = Membership.objects.create(workspace=self.s.workspace, role="reviewer",
                                               user=User.objects.create_user("Independent"), can_export=False)
        self.r = self.signed_in(self.peer)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"control"
        self.plan = generate(self.root)

    def act(self, client, link, action, **values):
        token = client.get(link).context["token"]
        self.assertEqual(client.post(link, dict(token=token, action=action, **values)).status_code, 302)

    def add(self, key):
        folder = self.root/key
        saved = save(self.c, (folder/"cost.csv").read_bytes())
        self.assertEqual(saved.status_code, 302)
        page = post(self.c, self.c.get(saved.url), "invoice", (folder/"invoice.json").read_bytes())
        revision = post(self.c, page, "match", confirm="yes")
        pk = self.c.get(revision.url).context["selected"].pk
        url = f"/desk/{pk}/"
        self.act(self.c, url, "target", amount=self.plan[key]["target"])
        self.act(self.c, url, "request", assignee=self.peer.pk, due=timezone.now().date()+timedelta(days=1))
        case = self.r.get(url).context["row"].check
        path = f"/cases/{case.pk}/"
        self.act(self.r, path, "respond", finding="verified", confirm="yes", note="Checked.")
        self.act(self.c, path, "resolve", confirm="yes", note="Agrees.")
        self.act(self.c, url, "close", confirm="yes")
        return f"/desk/year/{pk}/", url

    def test_issuer_required_even_with_equal_payer_and_amounts(self):
        from types import SimpleNamespace

        def bill(name, seller):
            return SimpleNamespace(provider="AWS", summary={"seller": seller}, invoice={"issuer": name})

        first = bill("Entity A", "Entity A")
        self.assertTrue(year.issuer_matches(first, None))
        self.assertTrue(year.issuer_matches(first, first))
        self.assertFalse(year.issuer_matches(bill("Entity B", "Entity B"), first))
        self.assertFalse(year.issuer_matches(bill("Entity A", ""), first))
        self.assertFalse(year.issuer_matches(bill("Entity A", "Entity B"), None))

    def test_missing_and_foreign(self):
        annual, _ = self.add("2024-06")
        self.assertContains(self.c.get(annual), "11 missing months")
        self.assertNotContains(self.r.get(annual), "Download year")
        self.assertEqual(self.c.post(annual).status_code, 409)
        other = self.signed_in(self.owner("Different"))
        self.assertEqual(other.get(annual).status_code, 404)
        self.assertEqual(other.post(annual).status_code, 404)

    def test_precision_integrity_and_revocation(self):
        for key in self.plan:
            if not key.endswith("-v2"):
                annual, url = self.add(key)
        page = self.c.get(annual)
        self.assertContains(page, "$1,605,050")
        form = dict(token=page.context["token"], confirm="yes")
        self.assertEqual(self.r.post(annual, form).status_code, 403)
        self.assertEqual(self.c.post(annual, dict(form, confirm=["yes", "yes"])).status_code, 409)
        data = self.c.post(annual, form).json()
        self.assertEqual(data["totals"]["variance"], "6150")
        self.assertEqual(data["totals"]["payable"], "1849230")
        self.assertEqual(len(data["months"]), 12)
        self.assertTrue(Audit.objects.filter(action="year.exported", actor_seat=self.s.pk).exists())
        with patch("enterprise.briefs.checksum", return_value="invalid"):
            self.assertEqual(self.c.post(annual, form).status_code, 409)
            self.assertNotContains(self.c.get(annual), "$1,605,050")
        with patch.object(year.full_history, "trend", return_value={"added": ["subscription"]}):
            self.assertNotContains(self.c.get(annual), "$1,605,050")
        self.act(self.c, url, "reopen", note="Correct target")
        self.assertEqual(self.c.post(annual, form).status_code, 409)
        self.act(self.c, url, "target", amount="180900.000000000001")
        self.act(self.c, url, "close", confirm="yes")
        self.assertEqual(self.c.post(annual, form).status_code, 409)
        self.assertEqual(self.c.get(annual).context["amounts"]["variance"], "6149.999999999999")
        self.assertContains(self.c.get(annual), "Owner targets up $0.000000000001")
        self.peer.delete()
        self.assertEqual(self.r.get(annual).status_code, 403)
