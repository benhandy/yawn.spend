"""Independent identity, version and intraday checks on the team monthly route."""
from . import full_bill
from .test_full import ROOT, URL, preview, save
from .test_ops import Rehearsal

SAMPLE = (ROOT / "invoice94/example/cost.csv").read_bytes().splitlines()
FIRST = SAMPLE[1].replace(b"8000,", b"4000,").replace(b"04-02T00:", b"04-01T12:")
SECOND = SAMPLE[1].replace(b"8000,", b"4000,").replace(b"line1,", b"second,").replace(
    b",Usage,2025-04-01T00:", b",Usage,2025-04-01T12:")
SPLIT = b"\n".join([SAMPLE[0], FIRST, SECOND, *SAMPLE[2:]])


class MonthlyIntervals(Rehearsal):
    def test_two_halves_then_gap_correction(self):
        self.assertEqual(full_bill.read(SPLIT)["total"], "240000")
        c = self.signed_in(self.owner("June"))
        partial = SPLIT.replace(b"04-01T12:", b"04-01T11:", 1)
        self.assertContains(preview(c, partial), "Uncovered AWS intervals")
        self.assertEqual(save(c, partial).status_code, 302)
        self.assertFalse(c.get(URL).context["report"]["comparable"])
        self.assertEqual(save(c, SPLIT, corrected="yes").status_code, 302)
        self.assertTrue(c.get(URL).context["report"]["comparable"])
        self.assertContains(c.get(URL + "?rows=2"), "2025-04-01T12:00:00Z")
        self.assertContains(c.get(URL + "?ref=ai"), "second")
        self.assertEqual(preview(c, partial).status_code, 422)

    def test_versions_overlap_and_ambiguous_ids(self):
        c = self.signed_in(self.owner("June"))
        mixed = b"\n".join([SAMPLE[0] + b",x-ReportVersion",
                           *(line + b",v1" for line in SAMPLE[1:]),
                           *(b"other-" + line + b",v2" for line in SAMPLE[1:])])
        self.assertContains(preview(c, mixed), "different AWS report version", status_code=422)
        self.assertEqual(preview(c, SPLIT.replace(b"second,", b"line1,")).status_code, 422)
        self.assertEqual(preview(c, SPLIT.replace(b"second,", b"pending,")).status_code, 422)
        report = full_bill.read(SPLIT.replace(b"04-01T12:", b"04-01T13:", 1))
        self.assertEqual((report["overlapping_rows"], report["total"], report["interval_gaps"]),
                         (1, "240000", 0))
