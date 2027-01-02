"""File inventory, exact cross-part accounting, authority and correction regressions."""
import gzip
from hashlib import sha256
import io
import json
from unittest import TestCase

from evaluation.files97.examples import delivery, cur
from evaluation.files97.panel import archive
from evaluation.files97.verify import pack
from . import full_bill, full_history, parser, retention
from .test_full import AZ, ROOT, URL, preview, post, save
from .test_ops import Rehearsal


def read(files):
    return full_bill.stream(io.BytesIO(pack(files)))


class Deliveries(TestCase):
    def test_parts_match_legacy_evidence(self):
        for files, path in ((cur(), "aws"), (delivery(), "azure")):
            result = read(dict(reversed(list(files.items()))))
            original = full_bill.read((ROOT / f"full96/example/{path}-full.csv").read_bytes())
            for key in ("fingerprint", "coverage", "meters", "total", "ai", "other", "unknown", "comparable"):
                self.assertEqual(result[key], original[key])
            for part in result["sources"]:
                self.assertEqual(part["digest"], sha256(files[part["name"]]).hexdigest())
                self.assertIn("CSV row 2", full_history.coordinate(result, part["first"]))

    def test_cross_part_ambiguity(self):
        files = delivery()
        part = gzip.decompress(files["part0.csv.gz"])
        changed = gzip.compress(part.replace(b",5500,", b",5501,"), compresslevel=1)
        m = json.loads(files["manifest.json"])
        m["byteCount"] += len(changed)-m["blobs"][1]["byteCount"]
        m["blobs"][1]["byteCount"] = len(changed)
        files.update({"manifest.json": json.dumps(m).encode(), "part1.csv.gz": changed})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            read(files)

    def test_folder_contradictions(self):
        files = delivery()
        m = json.loads(files["manifest.json"])
        for value in ("20250401", m["runInfo"]["runId"], "/cedar/"):
            doc = json.loads(files["manifest.json"])
            for item in doc["blobs"]:
                item["blobName"] = item["blobName"].replace(value, "other")
            with self.assertRaisesRegex(ValueError, "folder"):
                read(files | {"manifest.json": json.dumps(doc).encode()})

    def test_cur_columns_and_account(self):
        files = cur()
        key = "cedar-Manifest.json"
        doc = json.loads(files[key])
        for changed in (files[key].replace(b"UnblendedCost", b"BlendedCost"),
                        json.dumps(doc | {"account": "222222222222"}).encode(),
                        json.dumps(doc | {"account": "222222222222", "payerAccountId": "111111111111"}).encode()):
            with self.assertRaises(ValueError):
                read(files | {key: changed})

    def test_archive_integrity(self):
        compressed = gzip.compress(AZ)
        zipped = archive({"cost.csv": AZ})
        for data in (compressed[:-3], compressed + compressed, zipped[:-2], zipped + b"other",
                     archive({"cost.csv": zipped}), archive({"first.csv": AZ, "last.csv": AZ}),
                     archive({"../file.csv": AZ}), archive({"one.txt": AZ})):
            with self.assertRaises(ValueError):
                full_bill.read(data)
        with self.assertRaisesRegex(ValueError, "partition"):
            read({"part0.csv.gz": compressed})

    def test_single_invoice_stream(self):
        for provider, path in (("Azure", "multi95/example/azure.json"), ("AWS", "invoice94/example/invoice.json")):
            raw = (ROOT / path).read_bytes()
            compressed = gzip.compress(raw)
            result = parser.full_invoice(compressed, provider)
            self.assertEqual(result.pop("gzip_digest"), sha256(compressed).hexdigest())
            self.assertEqual(result, parser.full_invoice(raw, provider))
            for bad in (compressed + compressed, gzip.compress(b" " * 201000)):
                with self.assertRaises(ValueError):
                    parser.full_invoice(bad, provider)


class DeliveryReview(Rehearsal):
    def setUp(self):
        super().setUp()
        self.seat = self.owner("Aster")
        self.c = self.signed_in(self.seat)

    def test_inventory_binding_and_revisions(self):
        c = self.c
        first, fixed = delivery(), delivery(corrected=True)
        raw = pack(first)
        ticket = preview(c, raw)
        self.assertContains(ticket, "3 of 3 listed")
        self.assertEqual(post(c, ticket, "save", pack(dict(reversed(list(first.items())))),
                              confirm="yes").status_code, 409)
        self.assertEqual(save(c, raw).status_code, 302)
        self.assertContains(c.get(URL+"?rows=32"), "part1.csv.gz · CSV row 2")
        old = c.get(URL)
        self.assertContains(post(c, old, "export"), "All 3 listed parts supplied")
        del first["part1.csv.gz"]
        self.assertContains(preview(c, pack(first)), "2 of 3 report files", status_code=422)
        self.assertEqual(preview(c, gzip.compress(AZ)).status_code, 422)
        reused = fixed | {"manifest.json": fixed["manifest.json"].replace(b"0760aa41adae", b"0760aa41adac")}
        self.assertContains(preview(c, pack(reused)), "run is already saved", status_code=422)
        self.assertEqual(save(c, pack(fixed), corrected="yes").status_code, 302)
        self.assertEqual(post(c, old, "export").status_code, 409)
        self.assertContains(preview(c, raw), "superseded", status_code=422)
        self.assertContains(c.get(URL), "180,100")

    def test_deleted_ticket_never_reappears(self):
        retention.initialize()
        raw = pack(delivery())
        page = preview(self.c, raw)
        self.assertEqual(self.c.post("/delete/", {"confirm": "yes", "token": self.c.get("/delete/").context["token"]}).status_code, 302)
        self.assertEqual(post(self.c, page, "save", raw, confirm="yes").status_code, 409)
        self.assertNotContains(self.c.get(URL), "SUB-16")
