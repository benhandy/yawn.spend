"""Independent expected values for the two third-bill reviews."""
import re
from decimal import Decimal
from html import unescape
from unittest import TestCase, mock

from . import pairs


def amount(cell):
    return Decimal(cell.replace(",", "").replace("−", "-"))


class ThirdBill(TestCase):
    def test_match_is_scoped_to_the_selected_dates_before_the_appendix(self):
        from . import build
        rows, _, brief, story, _ = build.enterprise_sample()
        self.assertIn("Row 50 [3]", story)
        self.assertIn("17 Mar vs 17 Feb alone, USD +18,000", brief.split("Source records")[0])
        self.assertIn("four Tuesdays rose $43,000", rows)
        self.assertIn("rows 8, 29, 50 and 71", rows)

    def test_every_control_matches_the_charge_sum_in_the_right_order(self):
        from . import build
        _, pages = build.render("https://app.studio.test", "https://studio.test")
        expected = {"1": "248,000", "2": "312,000", "3": "291,000"}
        for key in ("12", "23", "13"):
            checks = pages["review.html"].split(f'id="checks-{key}"')[1].split("</details>")[0]
            self.assertEqual(re.findall(r"<td>([^<]+)</td>", checks),
                             [expected[number] for number in key for _ in range(2)])

    def test_reject_changed_charge_even_when_the_stated_total_stays_the_same(self):
        bill = pairs._load(*pairs.BILLS[0])
        bill["rows"][0]["amount"] = "0.01"
        with self.assertRaisesRegex(ValueError, "printed total"):
            pairs.checks("12", bill, bill, {})

    def test_printed_figures_and_briefs_follow_the_selected_pair(self):
        sections = re.findall(r'data-pair="(\d+)" hidden data-brief="([^"]+)">(.*?)</section>',
                              pairs.render(), re.S)
        self.assertEqual([item[0] for item in sections], ["23", "13"])
        for key, attr, ledger in sections:
            brief = unescape(attr)
            self.assertNotRegex(brief, r"South|North|Harbor|confirmed by the uploader")
            self.assertIn("cannot establish cause or realized savings", brief)
            self.assertEqual(brief.count("matches printed total on row 86"), 2)
            if key == "23":
                self.assertIn("14 Apr vs 17 Mar alone, USD −11,000", brief.split("Source records")[0])
                self.assertIn("Net change   USD -21000.00", brief)
                self.assertIn("17 Mar<br>14 Apr</th><td>50</td><td>23,200</td><td>12,200</td><td>−11,000", ledger)
                providers = (("South", 2, 200000, 177000), ("Harbor", 4, 45000, 46000), ("North", 3, 67000, 68000))
            else:
                self.assertIn("14 Apr vs 17 Feb alone, USD +7,000", brief.split("Source records")[0])
                self.assertIn("Net change   USD +43000.00", brief)
                self.assertIn("17 Feb<br>14 Apr</th><td>50</td><td>5,200</td><td>12,200</td><td>+7,000", ledger)
                providers = (("South", 2, 122000, 177000), ("North", 3, 76000, 68000), ("Harbor", 4, 50000, 46000))
            for i, (provider, start, before, after) in enumerate(providers, 1):
                self.assertIn(f"{i} {provider}", ledger)
                code = {"South": "A01", "North": "A02", "Harbor": "A03"}[provider]
                self.assertIn(f"Provider {i} = {code}", brief)
                self.assertIn(f"\n{code} · Provider {i}   {before}.00 → {after}.00", brief)
                rows = list(range(start, 86, 3))
                refs = ", ".join(map(str, rows))
                self.assertIn(f"Provider {i}   {before}.00 → {after}.00  ({after-before:+}.00)\n"
                              f"   Export 1 · source rows {refs}\n   Export 2 · source rows {refs}", brief)
                table = ledger.split(f"<caption>{provider} ·")[1].split("</table>")[0]
                cells = re.findall(r"<td>([^<]+)</td>", table)
                self.assertEqual(list(map(int, cells[::4])), rows)
                self.assertEqual(sum(map(amount, cells[1::4])), before)
                self.assertEqual(sum(map(amount, cells[2::4])), after)
                for j in range(0, len(cells), 4):
                    self.assertEqual(amount(cells[j+2]) - amount(cells[j+1]), amount(cells[j+3]))

    def test_equal_totals_are_insufficient_for_matched_rows(self):
        bill = pairs.finance.parse((pairs.ROOT / "next.csv").read_bytes(), "csv")
        bill["rows"][0]["number"] = 3
        with mock.patch.object(pairs.finance, "parse", return_value=bill):
            with self.assertRaisesRegex(ValueError, "source coordinates"):
                pairs._load(*pairs.BILLS[-1])

    def test_hold_example_fails_closed_if_the_bad_total_is_accepted(self):
        self.assertIn("$291,000.01", pairs.hold())
        bill = pairs.finance.parse((pairs.ROOT / "next.csv").read_bytes(), "csv")
        with mock.patch.object(pairs.finance, "parse", return_value=bill):
            with self.assertRaisesRegex(ValueError, "one-cent"):
                pairs.hold()
