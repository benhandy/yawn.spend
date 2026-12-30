"""The download key describes this review with alias-free source references."""
from django.conf import settings
from django.contrib.auth.models import User

from pilot import finance, store
from .models import Membership
from .test_ops import Rehearsal


class SpendHandoff(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("Studio")
        self.client = self.signed_in(self.seat)

    def test_first_file_and_brief_match_the_review(self):
        empty = self.client.get("/")
        self.assertContains(empty, 'href="/sample/previous.csv"', count=1)
        self.assertNotContains(empty, 'id="brief-key"')
        for index, name in enumerate(("previous.csv", "current.xlsx")):
            raw = (settings.ROOT / "examples/enterprise-v1" / name).read_bytes()
            store.save(self.seat, index, finance.parse(raw, name.split(".")[1]))
        page = self.client.get("/")
        self.assertContains(page, 'aria-describedby="brief-key"', count=1)
        self.assertContains(page, "Provider 1 is South.")
        self.assertContains(page, "row 50 of both exports")
        self.assertContains(page, 'href="/capacity/?example=aster"', count=1)
        brief = self.client.get(page.context["brief_url"])
        self.assertContains(brief, "Provider 1   122000.00 → 200000.00  (+78000.00)")
        self.assertContains(brief, "47, 50, 53", count=2)
        self.assertNotContains(brief, "South")
        self.assertNotContains(brief, "forecast")

    def test_distinct_source_coordinates_and_tied_cross_check(self):
        def save(index, rows):
            csv = "date,provider,amount,currency\n" + "".join(
                f"2025-02-0{index*7+1},{provider},{amount},USD\n" for provider, amount in rows)
            return store.save(self.seat, index, finance.parse(csv.encode(), "csv"))

        earlier = save(0, [("Aspen", "1000.000000000001"), ("Lime", "10")])
        later = save(1, [("Lime", "20"), ("Aspen", "1010.000000000001")])
        page = self.client.get("/")
        self.assertContains(page, "1,010.000000000001")
        self.assertContains(page, "row 2 of the earlier export and row 3 of the later one")
        brief = self.client.get(page.context["brief_url"])
        self.assertContains(brief, "Export 1 · 2025-02-01 · row 2 · USD 1000.000000000001")
        self.assertContains(brief, "Export 2 · 2025-02-08 · row 3 · USD 1010.000000000001")
        self.assertContains(brief, "Change on these two dates · USD +10.00")
        self.assertNotContains(brief, "Aspen")
        self.assertEqual(self.client.get(page.context["report_url"]).context["audit_text"], brief.content.decode())
        url = f"/check/{earlier.pk}/{later.pk}/"
        answer = dict(provider="Lime", amount="10", earlier="3", later="2")
        self.assertContains(self.client.post(url, answer), "Provider 2 is Lime.")
        reader = Membership.objects.create(user=User.objects.create_user("reader"),
                                           workspace=self.seat.workspace, role="reviewer")
        self.client.post("/governance/", dict(workspace=self.seat.workspace_id,
                                             membership=reader.pk, action="block",
                                             token=self.client.get("/governance/").context["permission_token"]))
        client = self.signed_in(reader)
        for view in (client.get("/"), client.post(url, answer)):
            self.assertNotContains(view, "brief-key")
            self.assertNotContains(view, "Download brief")
