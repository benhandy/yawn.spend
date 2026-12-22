from django.conf import settings
from django.contrib.auth.models import User
from pilot import store, finance
from .models import Membership
from .test_ops import Rehearsal


def sample(name):
    return finance.parse((settings.ROOT / "evaluation/returning" / (name + ".csv")).read_bytes(), "csv")


class Followup(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("Summit")
        self.client = self.signed_in(self.seat)
        self.a, self.b = [store.save(self.seat, n, sample(name))
                          for n, name in enumerate(("first", "second"))]
        self.url = f"/investigate/{self.a.pk}/{self.b.pk}/"
        self.plan = dict(token=self.client.get(self.url).context["token"], provider="Cedar",
                         question="usage", limit="65.000000000001")

    def test_revision_bound_and_stale(self):
        self.assertEqual(self.client.post(self.url, self.plan | {"limit": "1e5"}).status_code, 422)
        self.assertEqual(self.client.post(self.url, self.plan).status_code, 302)
        self.assertEqual(self.client.post(self.url, self.plan).status_code, 409)
        third = store.save(self.seat, 3, sample("third"))
        page = self.client.get(self.url)
        for term in ("-6.00", "Above threshold", "Cedar"):
            self.assertContains(page, term)
        form = dict(token=page.context["token"], outcome="reviewed", revision=self.b.pk)
        self.assertEqual(self.client.post(self.url, form).status_code, 409)
        form["revision"] = third.pk
        self.assertEqual(self.client.post(self.url, form).status_code, 302)
        self.assertContains(self.client.get(self.url), "Source records reviewed")
        store.save(self.seat, 5, third.data | {"checked": False, "control": None})
        self.assertContains(self.client.get(self.url), "follow-up bill was corrected")
        store.save(self.seat, 6, self.a.data | {"checked": False, "control": None})
        self.assertEqual(self.client.get(self.url).status_code, 409)
        self.assertContains(self.client.get("/"), "Original comparison corrected")
        store.erase(self.seat, 7)
        self.assertNotContains(self.client.get("/"), "Cedar")

    def test_reviewer_and_isolation(self):
        self.client.post(self.url, self.plan)
        reviewer = self.signed_in(Membership.objects.create(user=User.objects.create_user("Reader"),
                                  workspace=self.seat.workspace, role="reviewer"))
        self.assertContains(reviewer.get(self.url), "usage log")
        self.assertEqual(reviewer.post(self.url, self.plan).status_code, 403)
        self.assertEqual(self.signed_in(self.owner("Other")).get(self.url).status_code, 409)

    def test_no_silent_change_of_comparison(self):
        third = store.save(self.seat, 2, sample("third"))
        url = f"/investigate/{self.b.pk}/{third.pk}/"
        other = f"/investigate/{self.a.pk}/{third.pk}/"
        previous = self.client.get(other).context["token"]
        fields = self.plan | {"token": self.client.get(url).context["token"]}
        self.assertEqual(self.client.post(url, fields).status_code, 302)
        self.assertContains(self.client.get(other), "Your selected comparison")
        self.assertEqual(self.client.post(other, fields | {"token": previous}).status_code, 409)
