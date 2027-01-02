"""Deliveries generated independently of the reader, then mutated one control at a time."""
from decimal import Decimal
import gzip
import io
import json
from unittest import TestCase

from evaluation.enterprise_finance import corpus, reference
from evaluation.files97.verify import pack
from . import full_bill, full_history
from .test_full import URL, post, preview, save
from .test_ops import Rehearsal

FIRST, SECOND = "harbor-00001.csv.gz", "harbor-00002.csv.gz"
META = "harbor-Manifest.json"


def ledger(files):
    return full_bill.stream(io.BytesIO(pack(files)), local=True)


class NativeProjection(TestCase):
    def test_hourly_delivery_and_original_references(self):
        files = corpus.aws(4)
        parts = [reference.totals(files[name]) for name in (FIRST, SECOND)]
        result = ledger(dict(reversed(list(files.items()))))
        self.assertTrue(result["comparable"])
        self.assertEqual(result["count"], 1440)
        self.assertEqual(result["manifest"]["rows"], 1440)
        self.assertEqual(full_history.compare_invoice(result, result["control"]), "600")
        for bucket in ("ai", "other", "exception", "unknown", "total"):
            self.assertEqual(Decimal(result[bucket]), sum(part[0][bucket] for part in parts))
        self.assertEqual([r["name"] for r in result["sources"]], [FIRST, SECOND])
        self.assertEqual(full_history.coordinate(result, 722), SECOND + " · CSV row 2")
        rows = [line for block in result["pages"] for line in full_history.page_rows(block)]
        self.assertEqual(rows[720][3], "item-721")
        self.assertEqual(rows[0][6]["interval"], ["2025-04-01T00:00:00Z", "2025-04-01T01:00:00Z"])
        self.assertNotIn("private-resource", str(rows))
        self.assertEqual(len(rows[0][4]), 64)

    def test_execution_and_manifest_errors_are_atomic(self):
        files = corpus.aws(4, hours=24)
        raw = files[META]
        for old, new in [
                (b'"rowCount": 60', b'"rowCount": 59'), (b'"rowCount": 60', b'"rowCount": true'),
                (b"999999999999", b"111111111111"), (b"2025-04", b"2025-03"),
                (b"timestamp", b"string"), (b"line_item_product_code", b"line_item_resource_id"),
                (b"line_item_unblended_cost", b"line_item_blended_cost"),
                (b"00001.csv.gz", b"00002.csv.gz"), (b"harbor-00001.csv.gz", b"foreign-00001.csv.gz"),
                (b"00001.csv.gz", b"00001.parquet"), (b"s3://", b"https://"),
                (b"harbor/data", b"../harbor/data"), (b'"run-A"', b'"pending"')]:
            changed = raw.replace(old, new)
            self.assertNotEqual(raw, changed)
            with self.subTest(field=old), self.assertRaises(ValueError):
                ledger(files | {META: changed})
        for missing in (FIRST, SECOND, META):
            with self.assertRaises(ValueError):
                ledger({k: v for k, v in files.items() if k != missing})
        with self.assertRaisesRegex(ValueError, "manifest"):
            full_bill.read(files[FIRST])

    def test_conflicting_records_and_invoice_identity(self):
        files = corpus.aws(4, hours=24)
        original = gzip.decompress(files[SECOND])
        for old, new in [
                (b"item-31,", b"item-1,"), (b"item-31,", b"pending,"),
                (b"AB-04,", b"OTHER,"), (b"USD,", b"EUR,"),
                (b"Usage,", b"UsageGarbage,"), (b"2025-04-01T00:00:00Z,2025-04-02", b"2025-04-01T00:05:00Z,2025-04-02"),
                (b",48.24,", b",-48.24,"), (b"line_item_currency_code", b"currency")]:
            changed = original.replace(old, new, 1)
            self.assertNotEqual(original, changed)
            with self.subTest(field=old), self.assertRaises(ValueError):
                ledger(files | {SECOND: gzip.compress(changed)})
        for old, new in ((b"AB-04", b"AB-05"), (b"999999999999", b"999999999998"), (b"USD", b"EUR")):
            with self.assertRaises(ValueError):
                ledger(files | {"invoice.json": files["invoice.json"].replace(old, new)})


class MonthlyDataExports(Rehearsal):
    def test_verified_correction_and_rejection(self):
        client = self.signed_in(self.owner("Harbor"))
        files = corpus.aws(4, hours=24)
        self.assertContains(preview(client, pack(files)), "CUR 2.0")
        saved = save(client, pack(files))
        self.assertEqual(saved.status_code, 302)
        first = client.get(saved.url)
        self.assertEqual(first.context["difference"], "600")
        issued = post(client, first, "issue").url
        old_bytes = client.get(issued+"?download=1").content
        self.assertIn(b"AWS CUR 2.0", old_bytes)
        self.assertContains(client.get(saved.url+"&rows=32"), SECOND + " · CSV row 2")
        broken = dict(files)
        del broken[SECOND]
        self.assertEqual(preview(client, pack(broken)).status_code, 422)
        self.assertEqual(preview(client, pack(corpus.aws(4, hours=24, correction=1))).status_code, 422)
        revised = corpus.aws(4, run="run-B", hours=24, correction=60000, gap=0)
        updated = save(client, pack(revised), corrected="yes")
        self.assertEqual(updated.status_code, 302)
        self.assertEqual(client.get(updated.url).context["difference"], "0")
        self.assertEqual(client.get(issued+"?download=1").content, old_bytes)
        self.assertEqual(preview(client, pack(files)).status_code, 422)


def thirty_two():
    """Split the two existing streams without changing any posting."""
    files = corpus.aws(4, gap=0)
    meta = json.loads(files[META])
    prefix = meta["dataFiles"][0].rsplit("/", 1)[0]
    meta["dataFiles"] = []
    heading, *records = gzip.decompress(files.pop(FIRST)).splitlines(keepends=True)
    records.extend(gzip.decompress(files.pop(SECOND)).splitlines(keepends=True)[1:])
    for part in range(32):
        name = f"harbor-{part+1:05}.csv.gz"
        files[name] = gzip.compress(heading + b"".join(records[part*45:(part+1)*45]), mtime=0)
        meta["dataFiles"].append(prefix + "/" + name)
    files[META] = json.dumps(meta).encode()
    return files


class ManifestBounds(TestCase):
    def test_local_invoice_slot_is_not_an_extra_charge_part(self):
        files = thirty_two()
        result = ledger(files)
        self.assertEqual(result["count"], 1440)
        self.assertEqual(len(result["sources"]), 32)
        self.assertEqual(full_history.compare_invoice(result, result["control"]), "0")
        with self.assertRaisesRegex(ValueError, "32 report"):
            full_bill.read(pack(files))
        del files["invoice.json"]
        self.assertEqual(full_bill.read(pack(files))["count"], 1440)
        with self.assertRaises(ValueError):
            ledger(files | {"extra.csv.gz": files[FIRST]})

    def test_declared_overflow_before_decoding_charges(self):
        from unittest.mock import patch
        from evaluation.files97.examples import delivery
        for source, name in [(corpus.aws(4), META), (delivery(), "manifest.json")]:
            deltas = (5_000_000, 10_000_000) if name == META else (1_000_001,)
            for target in deltas:
                doc = json.loads(source[name])
                if name == META:
                    doc["additionalInfo"]["rowCount"] = target
                else:
                    doc["blobs"][0]["dataRowCount"] += target - doc["dataRowCount"]
                    doc["dataRowCount"] = target
                with self.subTest(target=target), patch("enterprise.delivery.records") as decode:
                    with self.assertRaisesRegex(ValueError, "Manifest exceeds 1,000,000"):
                        ledger(source | {name: json.dumps(doc).encode()})
                    decode.assert_not_called()

    def test_large_gzip_trailer_can_only_hold(self):
        from unittest.mock import patch
        from evaluation.enterprise_finance.corpus import azure
        content = azure("Mosaic", 4, 90)
        with patch("enterprise.delivery_files.unpack") as unpack:
            with self.assertRaisesRegex(ValueError, "expansion limit"):
                ledger({"cost.csv.gz": content[:-4] + (800_000_000).to_bytes(4, "little")})
            unpack.assert_not_called()
        with self.assertRaises(ValueError):
            ledger({"cost.csv.gz": content[:-4] + bytes(4)})
        self.assertEqual(ledger({"cost.csv.gz": content})["count"], 90)
