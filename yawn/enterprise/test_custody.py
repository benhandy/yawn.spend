"""Independent control, original-byte and retained-record checks on fictional pairs."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from zipfile import ZipFile, ZIP_DEFLATED

from evaluation.enterprise_finance.registers import cycle
from evaluation.files97.verify import pack
from . import custody
from .test_full import save
from .test_ops import Rehearsal


def command(*args):
    output = io.StringIO()
    with redirect_stdout(output):
        status = custody.main(list(map(str, args)))
    return status, json.loads(output.getvalue())


def install(parent, provider, month, gap=0):
    files, control, source = cycle(provider, month, gap=gap)
    data = parent/"originals"
    data.mkdir()
    for name, raw in files.items():
        (data/name).write_bytes(raw)
    (parent/"control").write_bytes(control)
    (parent/"provenance").write_bytes(source)
    return files, ["check", data, "--register", parent/"control", "--provenance", parent/"provenance",
                   "--pin", sha256(control).hexdigest()]


class IndependentControl(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_matching_totals_still_require_custody(self):
        _, args = install(self.root, "Azure", 4)
        status, draft = command("draft", args[1])
        self.assertEqual(status, 0)
        self.assertFalse(any(draft["checks"].values()))
        self.assertEqual(command(*args[:2])[0], 4)
        status, receipt = command(*args)
        self.assertEqual(status, 0)
        self.assertEqual(receipt["supplier_assurance"], "unverified")
        self.assertNotIn("MCA-11", json.dumps(receipt))
        self.assertEqual(command(*args[:-1], "0"*64)[0], 2)
        self.assertEqual(receipt["amounts_usd"]["total"], draft["expected"]["usd"]["total"])
        (self.root/"provenance").write_bytes(b"altered")
        self.assertEqual(command(*args)[0], 2)

    def test_nonzero_residual_stays_open(self):
        for gap, expected in [(-1, "-0.01"), (1, "0.01"), (60000, "600")]:
            parent = self.root/str(gap)
            parent.mkdir()
            _, args = install(parent, "AWS", 12, gap)
            status, receipt = command(*args)
            self.assertEqual(status, 3)
            self.assertEqual(receipt["residual_usd"], expected)

    def test_register_binds_file_even_when_arithmetic_agrees(self):
        _, args = install(self.root, "AWS", 12)
        source = args[1]/"invoice.json"
        source.write_bytes(source.read_bytes()+b" ")
        self.assertEqual(command(*args[:2])[0], 4)
        self.assertEqual(command(*args)[0], 2)
        source.unlink()
        source.symlink_to(self.root/"control")
        self.assertEqual(command(*args)[0], 2)

    def test_pin_is_insufficient_for_changed_plan_or_scope(self):
        _, args = install(self.root, "Azure", 3)
        control = self.root/"control"
        original = control.read_bytes()
        for old, new in [(b"true", b"1"), (b"BP-11", b"OTHER"),
                         (b'"synthetic"', b'"unreviewed"'), (b'"ai":', b'"ai":"0","ai":')]:
            altered = original.replace(old, new, 1)
            self.assertNotEqual(original, altered)
            control.write_bytes(altered)
            self.assertEqual(command(*args[:-1], sha256(altered).hexdigest())[0], 2)


    def test_series_requires_consecutive_registers_without_repeated_invoices(self):
        from unittest.mock import patch
        pins = {}
        for month in range(1, 13):
            name = f"Azure-2025-{month:02}"
            pins[name] = "0" * 64
            parent = self.root/name
            (parent/"originals").mkdir(parents=True)
            (parent/"register.json").touch()
            (parent/"provenance.json").touch()
        path = self.root/"pins.json"
        path.write_text(json.dumps(pins))
        pin = sha256(path.read_bytes()).hexdigest()
        responses = [(dict(provider="Azure", month=name[6:], invoice_identity_sha256=name,
                           scope_sha256="test", residual_usd="0"), 0) for name in pins]
        with patch.object(custody, "run", side_effect=responses):
            self.assertEqual(custody.series(self.root, pin)[1], 0)
        responses[2][0]["residual_usd"] = "600"
        responses[3][0]["residual_usd"] = "-600"
        with patch.object(custody, "run", side_effect=responses):
            self.assertEqual(custody.series(self.root, pin)[1], 3)
        for field in ("scope_sha256", "invoice_identity_sha256"):
            changed = responses.copy()
            changed[-1] = responses[-1][0] | {field: "other" if field == "scope_sha256" else "Azure-2025-01"}, 0
            with patch.object(custody, "run", side_effect=changed), self.assertRaises(custody.Hold):
                custody.series(self.root, pin)
        (self.root/"Azure-2025-11").rename(self.root/"elsewhere")
        with self.assertRaises(custody.Hold):
            custody.series(self.root, pin)


class Retained(Rehearsal):
    def test_verify_real_archive_and_reject_recomputed_manifest(self):
        owner = self.owner("Harbor")
        c = self.signed_in(owner)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            files, args = install(root, "AWS", 12)
            saved = save(c, pack(dict(reversed(list(files.items())))))
            self.assertEqual(saved.status_code, 302)
            review = c.get(saved.url).context["selected"].pk
            url = "/desk/records/"
            result = c.post(url, dict(token=c.get(url).context["token"], confirm="yes"))
            archive = root/"monthly.zip"
            archive.write_bytes(b"".join(result.streaming_content))
            args.extend(["--records", archive, "--workspace", owner.workspace_id, "--review", review])
            status, receipt = command(*args)
            self.assertEqual(status, 0, receipt)
            self.assertEqual(receipt["retained_review"]["review"], review)
            self.assertEqual(command(*args[:-3], owner.workspace_id+1, "--review", review)[0], 2)
            with ZipFile(archive) as z:
                entries = {name: z.read(name) for name in z.namelist()}
            name = f"reviews/{review}/rows.jsonl"
            data = entries[name].replace(b"item-1", b"item-0", 1)
            self.assertNotEqual(data, entries[name])
            entries[name] = data
            meta = json.loads(entries["manifest.json"])
            meta["files"][name]["sha256"] = sha256(data).hexdigest()
            entries["manifest.json"] = json.dumps(meta).encode()
            with ZipFile(archive, "w", compression=ZIP_DEFLATED) as z:
                for name, data in entries.items():
                    z.writestr(name, data)
            status, result = command(*args)
            self.assertEqual(status, 2)
            self.assertIn("rows differ", result["hold"])
