"""A single identity with different rights for each budget."""
from django.utils import timezone

from . import watch, watch_input
from .models import Membership, Workspace
from .test_ops import Rehearsal


class AccountList(Rehearsal):
    def seed(self, owner, scope, unit="USD", missing=0, limit="180000"):
        now = timezone.now()
        policy = watch_input.sample_policy(now.date()) | dict(scope=scope, kind=unit, limit=limit,
                                                            synthetic=False, interval=60)
        state = watch.change(owner, 0, "save", policy, now=now)
        rows = watch_input.sample_rows(policy, now.date())[:14-missing]
        return watch.change(owner, state["version"], "import", dict(rows=rows), now=now)

    def test_exceptions_and_revocation(self):
        a, b, c = self.owner("Lab"), self.owner("Books"), self.owner("Secret")
        view = Membership.objects.create(user=a.user, workspace=b.workspace, role="reviewer")
        self.seed(c, "Hidden")
        self.seed(a, "West", missing=2)
        state = self.seed(b, "East", "credits", limit="85000")
        watch.change(b, state["version"], "note", dict(note="Confidential text",
                                                      followup=timezone.now().date().isoformat()))
        client = self.signed_in(a)
        result = client.get("/choose/")
        self.assertEqual(result.context["attention"], 2)
        first, second = result.context["memberships"]
        self.assertEqual(first["pk"], view.pk)
        self.assertContains(result, "credits over")
        self.assertContains(result, "Follow-up due")
        self.assertEqual(second["detail"], "2 missing UTC days")
        for phrase in ("Secret", "Hidden", "Projected", "Confidential text"):
            self.assertNotContains(result, phrase)
        switch = dict(action="open", membership=view.pk)
        self.assertEqual(client.post("/choose/", switch).status_code, 302)
        view.delete()
        self.assertEqual(client.post("/choose/", switch).status_code, 404)
        self.assertNotContains(client.get("/choose/"), "East")

    def test_projected_and_no_combined_total(self):
        a, b = self.owner("West"), self.owner("East")
        Membership.objects.create(user=a.user, workspace=b.workspace, role="reviewer")
        self.seed(a, "Production")
        self.seed(b, "Testing", limit="700000")
        result = self.signed_in(a).get("/choose/")
        self.assertEqual(result.context["attention"], 1)
        self.assertContains(result, "$35,500 over")
        self.assertContains(result, "$484,500 left")
        self.assertNotContains(result, "880,000")

    def test_bounded_batch(self):
        a = self.owner("First")
        for i in range(24):
            Membership.objects.create(user=a.user, workspace=Workspace.objects.create(name=f"W{i}"),
                                      role="reviewer")
        client = self.signed_in(a)
        self.assertEqual(len(client.get("/choose/").context["memberships"]), 24)
        self.assertContains(client.get("/choose/?page=2"), "Open W23")

    def test_other_page_flags_without_disclosing_billing_data(self):
        a, b = self.owner("First"), self.owner("Second")
        for i in range(23):
            Membership.objects.create(user=a.user, workspace=Workspace.objects.create(name=f"W{i}"),
                                      role="reviewer")
        last = self.owner("Last")
        access = Membership.objects.create(user=a.user, workspace=last.workspace, role="reviewer")
        self.seed(last, "Unseen", missing=2)
        client = self.signed_in(a)
        page = client.get("/choose/")
        self.assertNotContains(page, "Unseen")
        self.assertContains(page, "Check other pages")
        request = dict(HTTP_X_PORTFOLIO_SCAN=page.context["scan"])
        url = "/choose/?page=2"
        self.assertEqual(client.get(url, **request).json(), dict(page=2, attention=1))
        self.assertEqual(self.signed_in(b).get(url, **request).status_code, 403)
        access.delete()
        self.assertEqual(client.get(url, **request).status_code, 403)
