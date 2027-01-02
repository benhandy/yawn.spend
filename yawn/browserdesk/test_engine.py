"""Synthetic input and CPython reference controls for the on-device worker."""
from base64 import b64encode
import json
from datetime import datetime, timedelta, timezone
import gzip
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from enterprise import agent_math, watch_math

from pilot import finance
from browserdesk.engine import dispatch

ROOT = Path(__file__).resolve().parents[1]
HEADER = "date,provider,amount,currency\n"
CHARGE = "2025-01-01,North,2.10,USD\n"


def source(raw, extension="csv"):
    if isinstance(raw, str):
        raw = raw.encode()
    return {"data": b64encode(raw).decode(), "format": extension}


def review(*files, **kwargs):
    result = dispatch(dict(op="review", files=list(files), **kwargs))
    return json.loads(json.dumps(result, allow_nan=False))


class Daily(TestCase):
    def test_reference_two_periods_reverse_order_and_scope(self):
        files = ROOT / "examples/enterprise-v1"
        first, last = (files / "previous.csv").read_bytes(), (files / "current.xlsx").read_bytes()
        inputs = [source(last, "xlsx"), source(first)]
        a, b = finance.parse(first, "csv"), finance.parse(last, "xlsx")
        for scope in (False, 1, "true"):
            item = review(*inputs, sameScope=scope)
            self.assertTrue(item["needsScope"])
            self.assertEqual(item["order"], [1, 0])
            self.assertEqual(item["analysis"], finance.review(b))
        item = review(*inputs, sameScope=True)
        self.assertFalse(item["needsScope"])
        for observed, expected in zip(item["bills"], (a, b), strict=True):
            self.assertEqual({k: observed[k] for k in expected}, expected)
        answer = item["analysis"]
        self.assertEqual(answer, finance.review(a, b, include_match=True))
        self.assertEqual(answer["change"], "+64000.00")
        self.assertEqual(item["offset"], "14000")
        self.assertIsNone(review(*inputs)["offset"])
        self.assertEqual(answer["match"]["change"], "+18000.00")
        self.assertEqual([r["number"] for r in answer["match"]["rows"]], [50, 50])

    def test_high_day_is_observed_unique_complete_and_exact(self):
        def bill(month, first, second):
            return source(HEADER + f"2026-{month}-01,Fir,{first},USD\n2026-{month}-02,Fir,{second},USD\n")
        flat = bill("09", "7", "7")
        high = bill("10", "7", "7.000000000001")
        self.assertIsNone(review(flat)["peak"])
        self.assertIsNone(review(flat, high)["peak"])
        result = review(high, flat, sameScope=True)
        self.assertEqual(result["peak"]["number"], 3)
        self.assertEqual(result["peak"]["date"], "2026-10-02")
        self.assertEqual(result["peak"]["amount"], "7.000000000001")
        self.assertNotIn("match", result["analysis"])
        for prior in (bill("09", "10", "1"), source(HEADER +
                "2026-09-01,Fir,4,USD\n2026-09-01,Fir,6,USD\n2026-09-02,Fir,1,USD\n")):
            repeated = review(prior, bill("10", "10", "8"), sameScope=True)
            self.assertEqual(repeated["analysis"]["change"], "+7.00")
            self.assertIsNone(repeated["peak"])
        for rows in ("01,Fir,10", "01,Fir,9\n02,Elm,2", "01,Fir,1\n01,Fir,3\n02,Fir,1",
                     "01,Fir,4\n02,Fir,1\n01,Elm,3\n02,Elm,2"):
            body = "".join(f"2026-10-{row},USD\n" for row in rows.splitlines())
            self.assertIsNone(review(source(HEADER + body))["peak"])

    def test_exact_json_tokens_and_tsv(self):
        raw = ('[{"date":"2025-01-01","provider":"First","amount":999999999999999.123456789012,"currency":"USD"},'
               '{"currency":"USD","date":"2025-01-01","provider":"Second","amount":"0.000000000001"},'
               '{"date":"","provider":"Total","amount":999999999999999.123456789013,"currency":"USD"}]')
        bill = review(source(raw, "json"))["bills"][0]
        self.assertEqual(bill["total"], "999999999999999.123456789013")
        self.assertEqual([row["number"] for row in bill["rows"]], [1, 2])
        self.assertEqual(bill["control"], 3)
        tsv = (HEADER + CHARGE).replace(",", "\t")
        self.assertEqual(review(source(tsv, "tsv"))["analysis"], finance.review(finance.parse(
            (HEADER + CHARGE).encode(), "csv")))

    def test_never_accept_ambiguous_types_or_repeated_keys(self):
        row = '{"date":"2025-01-01","provider":"First","amount":2.1,"currency":"USD"}'
        for change in ['2.1,"amount":2.1', '2.1e1', 'NaN', 'false', '[2.1]', 'null', '2.1000000000001']:
            result = review(source("[" + row.replace("2.1", change) + "]", "json"))
            self.assertFalse(result["ok"], change)
        result = review(source("[" + row + "," + row + "]", "json"))
        self.assertIn("JSON item 2.", result["error"])

    def test_fail_closed_without_returning_partial_rows_or_untrusted_text(self):
        sample = HEADER + CHARGE
        for item in [
            sample + CHARGE.replace("2.10", "2.1"),
            sample + CHARGE.replace("01-01", "01-03"),
            sample + CHARGE.replace("USD", "EUR"),
            sample + ",Total,2.11,USD",
            sample.replace("amount", "currency"),
            sample.replace("North", "OpenAI credits"),
            sample.replace("North", "=1+private-token"),
            sample.replace("2.10", "-2.10"),
            sample.replace("2025", "9999"),
            sample.replace("2.10", "1" * 1_000_001),
        ]:
            result = review(source(item))
            self.assertEqual(set(result), {"ok", "error"})
            self.assertFalse(result["ok"])
            self.assertNotIn("private-token", result["error"])
        self.assertFalse(review()["ok"])
        self.assertFalse(review(*([source(sample)] * 3))["ok"])
        self.assertFalse(review({"format": "csv", "data": "!"})["ok"])

    def test_single_complete_gzip_with_a_bounded_expansion(self):
        raw = (HEADER + CHARGE).encode()
        compressed = gzip.compress(raw)
        bill = review(source(compressed, "csv.gz"))["bills"][0]
        self.assertTrue(bill["compressed"])
        self.assertEqual(bill["total"], "2.10")
        for broken in (raw, compressed[:-3], compressed + compressed, compressed + b" ", gzip.compress(b"x" * 1_000_001)):
            self.assertFalse(review(source(broken, "csv.gz"))["ok"])
        self.assertFalse(review(source(compressed, "xlsx.gz"))["ok"])

    def test_incompatible_pairs_and_absent_provider(self):
        original = source(HEADER + CHARGE)
        second = CHARGE.replace("01-01", "01-08")
        for raw in [CHARGE, second.replace("USD", "EUR"), second + second.replace("01-08", "01-09"),
                    second.replace("North", "NORTH")]:
            self.assertFalse(review(original, source(HEADER + raw), sameScope=True)["ok"])
        updated = source(HEADER + second.replace("North", "South"))
        answer = review(original, updated, sameScope=True)["analysis"]
        self.assertEqual({r["provider"]: (r["before"], r["after"]) for r in answer["drivers"]},
                         {"North": ("2.10", "Absent"), "South": ("Absent", "2.10")})


class Budget(TestCase):
    options = dict(limit="200", end="2025-01-10", matched=True)

    def test_all_providers_daily_and_reference_forecast(self):
        raw = HEADER + "".join(
            f"2025-01-0{day},{provider},{value},USD\n"
            for day in (2, 1, 3) for provider, value in [("East", "11.003"), ("West", "9.997")]
        )
        today = datetime(2025, 1, 4, tzinfo=timezone.utc)
        with patch("browserdesk.engine.utc", return_value=today):
            result = review(source(raw), budget=self.options)["budget"]
        policy = dict(threshold=95, scope="Checked", freshness=0, kind="USD",
                      start="2025-01-01", end="2025-01-10", limit="200")
        expected = watch_math.evaluate(policy, [[f"2025-01-0{i}", "21"] for i in range(1, 4)], today.date())
        self.assertEqual(result, expected)
        self.assertEqual((result["used"], result["pace"], result["excess"], result["crossing"]),
                         ("$63", "$21", "$10", "2025-01-10"))

    def test_daily_eligibility_uses_exact_totals_before_offering_a_check(self):
        split = CHARGE.replace("2.10", "2.101")
        self.assertFalse(review(source(HEADER + split))["budgetEligible"])
        self.assertFalse(review(source(HEADER + CHARGE.replace("USD", "EUR")))["budgetEligible"])
        self.assertFalse(review(source(HEADER + CHARGE.replace("2.10", "1000000000000")))["budgetEligible"])
        combined = split + CHARGE.replace("North", "South").replace("2.10", "0.009")
        self.assertTrue(review(source(HEADER + combined))["budgetEligible"])

    def test_extreme_budget_ratios_do_not_round_across_json_parse(self):
        start = datetime(2024, 1, 1)
        raw = HEADER + "".join(
            f"{(start + timedelta(days=n)).date()},East,999999999999.99,USD\n" for n in range(366))
        result = review(source(raw), budget=dict(limit="0.01", end="2024-12-31", matched=True))["budget"]
        self.assertEqual(result["used"], "$365,999,999,999,996.34")
        self.assertEqual(result["risk_band"], "365999999999996340")

    def test_stale_missing_closed_and_budget_mismatch(self):
        bill = source(HEADER + CHARGE)
        with patch("browserdesk.engine.utc", return_value=datetime(2025, 1, 2, tzinfo=timezone.utc)):
            self.assertEqual(review(bill, budget=self.options)["budget"]["status"], "missing")
        stale = review(bill, budget=self.options)["budget"]
        self.assertEqual((stale["status"], stale["outlook"]), ("stale", ""))
        closed = review(bill, budget=dict(limit="2.10", matched=True, end="2025-01-01"))["budget"]
        self.assertEqual((closed["status"], closed["remaining"]), ("closed", "$0"))
        for item, options in [
            (CHARGE.replace("2.10", "2.101"), {}),
            (CHARGE.replace("USD", "EUR"), {}),
            (CHARGE, dict(limit="10.001")), (CHARGE, dict(limit="1e200")),
            (CHARGE, dict(end="private-token")), (CHARGE, dict(end="2024-12-31")),
            (CHARGE, dict(matched=1)),
        ]:
            result = review(source(HEADER + item), budget=self.options | options)
            self.assertTrue(result["ok"])
            self.assertNotIn("budget", result)
            self.assertNotIn("private-token", result["budgetError"])


class Capacity(TestCase):
    def simulate(self, growth, **edits):
        plan = agent_math.ASTER | {"matched": True} | edits
        return json.loads(json.dumps(dispatch(dict(op="capacity", plan=plan, growth=growth))))

    def test_exact_plan_parity_and_credit_intensity(self):
        for growth in range(-100, 101, 5):
            result = self.simulate(growth)["capacity"]
            reference = agent_math.calculate(agent_math.ASTER, growth)
            for field in ("unit_exact", "tasks_left", "days_left", "baseline"):
                self.assertEqual(result[field], reference[field])
            case = result["scenario"]
            self.assertEqual({k: case[k] for k in reference["scenario"]}, reference["scenario"])
        case = self.simulate(50)["capacity"]["scenario"]
        self.assertEqual((case["tasks_day"], case["excess"], case["cost"], case["first_over"]),
                         ("900", "96,000", "2,400.00", "29 Apr 2026"))
        self.assertEqual(case["stress_cost"], "6,450.00")
        self.assertEqual(self.simulate(25)["capacity"]["scenario"]["balance"], "12,000")
        self.assertIsNone(self.simulate(50, price="")["capacity"]["scenario"]["cost"])

    def test_hold_missing_scope_excess_precision_and_bad_dates(self):
        for growth in (True, 5.0, 7, -101, 110):
            self.assertFalse(self.simulate(growth)["ok"])
        for edits in (dict(used="0"), dict(allowance="0"), dict(price="1e-20"), dict(completed="0"),
                      dict(used="0.1234567"), dict(matched=1), dict(through="2026-04-30"),
                      dict(through="private-token"), dict(end="2027-04-30")):
            result = self.simulate(0, **edits)
            self.assertFalse(result["ok"])
            self.assertNotIn("private-token", result["error"])


class Native(TestCase):
    folder = ROOT / "evaluation"
    usage = folder / "native93/example"
    api = folder / "multi95/example"

    def test_single_scope_source_records(self):
        for path, amount, issuer in [
            (self.usage / "cur.csv", "240000.00", "AWS"),
            (self.usage / "focus.csv", "240000.00", "Microsoft"),
            (self.usage / "statement.csv", "242400.00", "AWS"),
            (self.api / "azure.csv", "180000.00", "Microsoft Azure"),
        ]:
            raw = path.read_bytes()
            report = review(source(gzip.compress(raw), "csv.gz"))
            bill = report["bills"][0]
            self.assertEqual((bill["total"], bill["cycleEnd"]), (amount, "2025-04-30"))
            self.assertEqual(bill["checked"], path.name == "statement.csv")
            self.assertEqual([r["number"] for r in bill["rows"]], list(range(2, 32)))
            self.assertEqual({r["provider"] for r in bill["rows"]}, {issuer})
            self.assertNotRegex(json.dumps(report), "222222222222|111111111111|CEDAR-427|ba01|statement_hash")

    def test_document_identity_survives_case_changes(self):
        first = (self.usage / "statement.csv").read_bytes()
        later = first.replace(b"2025-04", b"2025-06")
        for ref in (b"B1", b"b1"):
            result = review(source(first), source(later.replace(b",B1,", b"," + ref + b",")), sameScope=True)
            self.assertIn("same document reference", result["error"])
        self.assertTrue(review(source(first), source(later.replace(b",B1,", b",B2,")), sameScope=True)["ok"])

    def test_scope_continuity_and_source_cycle_not_overridable(self):
        first = (self.usage / "cur.csv").read_bytes()
        # Compare two distinct complete 30-day months. A user switch cannot
        # overrule known differences in scope, issuer, layout or coverage.
        second = first.replace(b"2025-04", b"2025-06").replace(b"2025-05", b"2025-07")
        self.assertEqual(review(source(first), source(second), sameScope=True)["analysis"]["change"], "0.00")
        for bad in [second.replace(b"222222222222", b"333333333333"),
                    second.replace(b"AmazonBedrock", b"Other"),
                    second.replace(b",USD,8000", b",EUR,8000"),
                    second.replace(b"222222222222", b"333333333333", 1),
                    second.replace(b"Usage,", b"Credit,", 1),
                    second.replace(b"line2,", b"line1,", 1)]:
            self.assertFalse(review(source(first), source(bad), sameScope=True)["ok"])
        partial = b"\n".join(first.splitlines()[:-1])
        report = review(source(partial), budget=dict(limit="260000", matched=True, end="2025-04-29"))
        self.assertIn("cycle end", report["budgetError"])
        self.assertFalse(review(source(partial), source(second), sameScope=True)["ok"])

    def test_ungrouped_daily_costs_cents_and_original_order(self):
        for name, amount in [("openai.json", "6400.25"), ("claude.json", "7880.1223")]:
            raw = (self.api / name).read_bytes()
            report = review(source(raw, "json"))["bills"][0]
            self.assertEqual((report["total"], report["rows"][0]["number"]), (amount, 1))
            self.assertFalse(review(source(raw.replace(b'"has_more": false', b'"has_more": true'), "json"))["ok"])
        data = json.loads((self.api / "openai.json").read_text())
        row = data["data"][0]
        data["data"].insert(0, dict(row, start_time=row["start_time"]+86400, end_time=row["end_time"]+86400))
        bill = review(source(json.dumps(data), "json"))["bills"][0]
        self.assertEqual([r["number"] for r in bill["rows"]], [2, 1])
        self.assertEqual(bill["total"], "12800.50")
        row["results"][0]["project_id"] = "private-token"
        held = review(source(json.dumps(data), "json"))
        self.assertFalse(held["ok"])
        self.assertNotIn("private-token", held["error"])


class Invoice(TestCase):
    case = ROOT / "evaluation/invoice94/example"
    azure = ROOT / "evaluation/multi95/example"

    def test_bound_aws_pre_tax_discrepancy_never_changes_usage(self):
        costs, doc = (self.case / "cost.csv").read_bytes(), (self.case / "invoice.json").read_bytes()
        result = review(source(costs), invoice=source(doc, "json"),
                        budget=dict(matched=True, end="2025-04-30", limit="250000"))
        self.assertEqual(result["bills"][0]["invoiceEligible"], "AWS")
        self.assertEqual(result["invoice"], dict(before="242400", tax="19392", total="261792",
                                                cost="240000.00", delta="2400"))
        self.assertEqual(result["budget"]["remaining"], "$10,000")
        self.assertNotRegex(json.dumps(result), "111111111111|9000000425")
        for wrong in (doc.replace(b"9000000425", b"9000000426"), doc.replace(b"111111111111", b"222222222222"),
                      doc.replace(b"261792", b"261793"), doc.replace(b"2025", b"2024")):
            self.assertFalse(review(source(costs), invoice=source(wrong, "json"))["ok"])
        partial = source(b"\n".join(costs.splitlines()[:-1]))
        self.assertFalse(review(partial)["bills"][0]["invoiceEligible"])
        self.assertFalse(review(partial, invoice=source(doc, "json"))["ok"])

    def test_comparison_requires_an_issuer_bound_to_the_export(self):
        costs = (self.case / "cost.csv").read_bytes()
        unbound = costs.replace(b",bill/InvoicingEntity", b"").replace(b',"Amazon Web Services, Inc."', b"")
        doc = (self.case / "invoice.json").read_bytes()
        other = doc.replace(b"Amazon Web Services, Inc.", b"Another Seller").replace(
            b"242400", b"240000").replace(b"261792", b"259392")
        for invoice in (doc, other):
            checked = review(source(unbound), invoice=source(invoice, "json"))
            self.assertTrue(checked["ok"])
            self.assertFalse(checked["bills"][0]["invoiceIssuerBound"])
            self.assertNotIn("Another Seller", json.dumps(checked))
        self.assertTrue(review(source(costs))["bills"][0]["invoiceIssuerBound"])
        self.assertFalse(review(source(costs), invoice=source(other, "json"))["ok"])

    def test_equal_totals_still_require_azure_profile_invoice_and_month(self):
        costs = (self.azure / "azure.csv").read_bytes()
        doc = (self.azure / "azure.json").read_bytes()
        matched = costs.replace(b",5500\n", b",14500\n", 1)
        self.assertEqual(review(source(costs), invoice=source(doc, "json"))["invoice"]["delta"], "9000")
        result = review(source(matched), invoice=source(doc, "json"))
        self.assertEqual(result["bills"][0]["invoiceEligible"], "Azure")
        self.assertTrue(result["bills"][0]["invoiceIssuerBound"])
        self.assertEqual(result["invoice"]["delta"], "0")
        self.assertFalse(result["bills"][0]["checked"])
        for wrong in (doc.replace(b"BP-444", b"BP-445"), doc.replace(b"CEDAR-427", b"CEDAR-428"),
                      doc.replace(b"G95000425", b"G95000426"), doc.replace(b"2025", b"2024"),
                      doc.replace(b'"value": 0', b'"value": 10', 1)):
            self.assertFalse(review(source(matched), invoice=source(wrong, "json"))["ok"])
        first = source(HEADER + CHARGE)
        self.assertFalse(review(first, invoice=source(doc, "json"))["ok"])


class Transport(TestCase):
    def test_reopen_rechecks_sources_without_inheriting_scope_or_fields(self):
        first = source(HEADER + CHARGE)
        second = source(HEADER + CHARGE.replace("01-01", "01-02"))
        saved = dict(version=1, files=[dict(first, name="untrusted"), second], sameScope=True,
                     budget={"limit": "1"}, analysis={"total": "5"})
        result = dispatch(dict(op="reopen", saved=json.dumps(saved)))
        self.assertTrue(result["needsScope"])
        self.assertEqual(result["restored"], [first, second])
        self.assertNotIn("budget", result)
        self.assertEqual(result["bills"][0]["total"], "2.10")
        for bad in [dict(saved, version=True), dict(saved, files=[None]), dict(saved, files=[]),
                    dict(saved, files=[dict(first, data="not-valid")])]:
            self.assertFalse(dispatch(dict(op="reopen", saved=json.dumps(bad)))["ok"])
        for bad in ['{"files":[],' + json.dumps(saved)[1:], '{"x":NaN,' + json.dumps(saved)[1:]]:
            self.assertFalse(dispatch(dict(op="reopen", saved=bad))["ok"])

    def test_expanded_workbook_budget(self):
        from io import BytesIO
        from zipfile import ZipFile, ZIP_DEFLATED
        sample = BytesIO()
        with ZipFile(sample, "w", ZIP_DEFLATED) as z:
            z.writestr("xl/test.xml", b" " * 8_000_001)
        result = review(source(sample.getvalue(), "xlsx"))
        self.assertIn("8 MB expanded", result["error"])


@patch("browserdesk.engine.ALLOW_ARCHIVES", False)
class PortableBoundary(TestCase):
    def test_private_duplicate_inspection_keeps_the_original_reader(self):
        from enterprise.duplicates import inspect
        from pilot.test_finance import workbook
        raw = (HEADER + CHARGE + CHARGE).encode()
        self.assertFalse(review(source(raw))["ok"])
        case = inspect(raw, "csv")
        self.assertEqual((case["first"], case["second"]), (2, 3))
        self.assertEqual(set(case["options"]), {"single", "separate"})
        self.assertIsNone(inspect(workbook(), "xlsx"))
        with self.assertRaises(finance.Hold):
            inspect(workbook(title="Daily costs"), "xlsx")

    def test_daily_costs_is_a_specific_browser_title_only(self):
        from pilot.test_finance import workbook
        raw = workbook(title="Daily costs")
        with self.assertRaises(finance.Hold):
            finance.parse(raw, "xlsx")
        with patch("browserdesk.engine.ALLOW_ARCHIVES", True):
            self.assertTrue(review(source(raw, "xlsx"))["ok"])
            for title in ("Daily costs (cents)", "Daily costs forecast", "Outstanding costs", "Payments"):
                self.assertFalse(review(source(workbook(title=title), "xlsx"))["ok"])

    def test_matching_invoice_cannot_arrive_compressed(self):
        path = ROOT / "evaluation/invoice94/example"
        cost = source((path / "cost.csv").read_bytes())
        raw = (path / "invoice.json").read_bytes()
        with patch("browserdesk.engine.PORTABLE", True):
            self.assertTrue(review(cost, invoice=source(raw, "json"))["ok"])
            with patch("browserdesk.portable.gunzip") as inflate:
                self.assertFalse(review(cost, invoice=source(gzip.compress(raw), "json.gz"))["ok"])
                inflate.assert_not_called()


@patch("browserdesk.engine.ALLOW_ARCHIVES", False)
class DistributionPolicy(TestCase):
    def test_hold_before_decompression_including_restore_and_invoice(self):
        cost = source((ROOT / "evaluation/invoice94/example/cost.csv").read_bytes())
        files = [source((ROOT / "examples/enterprise-v1/current.xlsx").read_bytes(), "xlsx")]
        files += [source(gzip.compress((HEADER + CHARGE).encode()), ext + ".gz")
                  for ext in ("csv", "tsv", "json")]
        with patch("browserdesk.engine._workbook") as workbook, patch("zlib.decompressobj") as inflate:
            for item in files:
                saved = json.dumps(dict(version=1, files=[item]))
                results = (review(item, allowArchives=True), review(cost, invoice=item),
                           dispatch(dict(op="reopen", saved=saved)), review(dict(item, format="csv")))
                for result in results:
                    self.assertFalse(result["ok"])
                    self.assertIn("uncompressed", result["error"])
            workbook.assert_not_called()
            inflate.assert_not_called()

    def test_valid_csv_and_saved_pair_still_require_confirmation(self):
        files = [source(HEADER + CHARGE), source(HEADER + CHARGE.replace("01-01", "01-02"))]
        saved = json.dumps(dict(version=1, files=files))
        result = dispatch(dict(op="reopen", saved=saved))
        self.assertTrue(result["needsScope"])
        self.assertEqual(result["analysis"]["change"], "")
        self.assertIsNone(result["offset"])
        self.assertTrue(review(*files, sameScope=True)["ok"])
