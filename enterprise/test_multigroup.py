"""Source decisions remain separate from the independent control panel."""
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile

from pilot import finance, store
from . import duplicates, jobs, parser
from .test_ops import Rehearsal


def raw(name):
    return (settings.ROOT / "evaluation/groups" / f"{name}.csv").read_bytes()


class GroupedCharges(Rehearsal):
    def setUp(self):
        super().setUp()
        self.member = self.owner("Group")
        self.client = self.signed_in(self.member)
        self.first = store.save(self.member, 0, finance.parse(raw("baseline"), "csv"))
        held = jobs.enqueue(self.member, 1, raw("ambiguous"), "csv")
        jobs.work_once()
        self.url = f"/imports/{held.pk}/"

    def attempt(self, decisions, file="corrected"):
        hold = self.client.get(self.url)
        self.assertContains(hold, 'name="decision"', count=3)
        return self.client.post("/preview/", dict(
            token=hold.context["token"], decision=decisions, confirmed="yes",
            file=SimpleUploadedFile("new.csv", raw(file))))

    def test_complete_repair(self):
        for counts in (["1", "2"], ["1", "2", "2", "2"], ["1", "3", "2"],
                       ["single"], ["122"], ["1", "0", "1"]):
            self.assertEqual(self.attempt(counts).status_code, 422)
        for counts, name in ((["1", "2", "2"], "wrong"), (["3", "2", "2"], "corrected")):
            pending = self.attempt(counts, name)
            jobs.work_once()
            response = self.client.get(pending.url)
            self.assertContains(response, "Return to source check")
            self.assertEqual(store.history(self.member), [self.first])

        pending = self.attempt(["1", "2", "2"])
        jobs.work_once()
        preview = self.client.get(pending.url)
        self.assertContains(preview, "Owner reported 2 postings", count=2)
        self.client.post("/save/", {"token": preview.context["token"], "scope": "yes"})
        home = self.client.get("/")
        self.assertEqual(home.context["result"]["change"], "+6.00")
        self.assertEqual([(r["provider"], r["change"]) for r in home.context["result"]["drivers"]],
                         [("Ash", "+8.00"), ("Pine", "-2.00"), ("Bay", "0.00"), ("Oak", "0.00")])
        brief = self.client.get(home.context["brief_url"]).content.decode()
        for old, current in (("2, 3, 4", 4), ("5, 6", 3), ("7, 8, 9", 2)):
            self.assertIn(f"Prior CSV rows {old} → current row {current}", brief)
        self.assertNotIn("Pine", brief)
        self.assertIn("Posting identities unverified", brief)

    def test_single_triple_and_collision(self):
        data = b"date,provider,amount,currency\n" + b"2025-01-01,Q,0.000000000001,USD\n" * 3
        total = b",Total,0.000000000002,USD\n"
        with self.assertRaises(duplicates.Repeated) as held:
            parser.parse(data+total, "csv")
        replacement = finance.parse(b"date,provider,amount,currency\n"
                                    b"2025-01-01,Q,0.000000000002,USD\n"+total, "csv")
        duplicates.verify(replacement, held.exception.case, "2")
        self.assertEqual(replacement["resolution"]["groups"][0]["count"], 2)
        with self.assertRaises(finance.Hold):
            duplicates.verify(replacement, held.exception.case, "1")

        # Group A's two charges would collide with an unrelated existing row.
        control = b",Total,0.000000000004,USD\n"
        collision = data + b"2025-01-01,Q,0.000000000002,USD\n" + control
        replacement = finance.parse(b"date,provider,amount,currency\n"
                                    b"2025-01-01,Q,0.000000000004,USD\n"+control, "csv")
        with self.assertRaises(duplicates.Repeated) as held:
            parser.parse(collision, "csv")
        with self.assertRaises(finance.Hold):
            duplicates.verify(replacement, held.exception.case, "2")

    def test_group_count_boundary(self):
        def source(size):
            return (b"date,provider,amount,currency\n" +
                    b"".join(f"2025-02-02,P{i},1,USD\n".encode()*2 for i in range(size)) +
                    f",Total,{size},USD\n".encode())
        with self.assertRaises(duplicates.Repeated) as held:
            parser.parse(source(8), "csv")
        self.assertEqual(duplicates.encode(held.exception.case, ["1"]*8), "11111111")
        with self.assertRaises(finance.Hold) as stop:
            parser.parse(source(9), "csv")
        self.assertNotIsInstance(stop.exception, duplicates.Repeated)

    def test_scope_and_bounds(self):
        source = raw("ambiguous")
        for data in (source.split(b",Total")[0], source.replace(b"Bay,10.00,USD", b"Bay,10.00,EUR"),
                     source.replace(b"66.00,USD", b"66.00,EUR"),
                     source.replace(b"2025-02-08,Bay", b"2025-02-09,Bay"),
                     source.replace(b"2025-02-05,Pine,12.00,USD\n", b"2025-02-05,Pine,12.00,USD\n"*9)):
            with self.assertRaises(finance.Hold) as stop:
                parser.parse(data, "csv")
            self.assertNotIsInstance(stop.exception, duplicates.Repeated)
