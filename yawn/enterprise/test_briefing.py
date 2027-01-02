from django.test import SimpleTestCase

from .month_brief import relative
from .test_full import AZ, FIX, MAY, URL, save
from .test_ops import Rehearsal


class Ratios(SimpleTestCase):
    def test_no_invented_change(self):
        for a, b in [("0", "0"), ("4", "0"), ("1.00001", "1"), ("0.0001", "1"), ("12", "12")]:
            self.assertFalse(relative(a, b))
        self.assertEqual(relative("180000", "124000"), "45.2% higher")
        self.assertEqual(relative("0", "0.000000000001"), "100.0% lower")


class ReturnVisit(Rehearsal):
    def test_revisions_are_scoped_and_seen_once(self):
        c = self.signed_in(self.owner("Elm"))
        other = self.signed_in(self.owner("Beech"))
        self.assertEqual(save(c, AZ).status_code, 302)
        self.assertIsNotNone(c.get("/").context["cloud_review"])
        self.assertIsNone(other.get("/").context["cloud_review"])
        first = c.get(URL)
        self.assertFalse(first.context["revisit"])
        self.assertEqual(save(c, MAY).status_code, 302)
        latest = c.get(URL)
        self.assertIn("April 2025", latest.context["revisit"])
        self.assertEqual(len(latest.context["story"]["lookup"]["driver"]["days"]), 31)
        c.get(URL + first.context["review_url"])
        self.assertFalse(c.get(URL).context["revisit"])
        self.assertEqual(save(c, FIX, corrected="yes").status_code, 302)
        self.assertIn("updated", c.get(URL).context["revisit"])
        self.assertFalse(c.get(URL).context["revisit"])
        self.assertNotContains(other.get(URL), "April 2025")
