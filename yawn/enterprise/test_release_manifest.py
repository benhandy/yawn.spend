from hashlib import sha256
from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile, ZipInfo

from .release_manifest import package_inventory, validate_path, verify_zip


class ReleaseEvidence(TestCase):
    def test_excluded_runtime_paths(self):
        for path in ("private/session", "scratch/.env", "x.p12", ".venv/pyvenv.cfg",
                     "../outside", "/absolute", "db.sqlite3", "reports/archive"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                validate_path(path)

    def test_unpinned_record_refused(self):
        for record in (b"foo==1", b"foo>=2", b"foo==1 --hash=sha256:bad"):
            with self.assertRaises(ValueError):
                list(package_inventory("yawn/enterprise/runtime.lock", record))

    def test_archive_must_match_the_release_exactly(self):
        digest = sha256(b"record").hexdigest()
        manifest = dict(commit="abc", files={"sample": dict(sha256=digest, bytes=6, mode="100644")})

        def check(data, *, extra=False, commit=b"abc"):
            package = BytesIO()
            with ZipFile(package, "w") as output:
                output.comment = commit
                entry = ZipInfo("src/sample")
                entry.external_attr = 0o100644 << 16
                output.writestr(entry, data)
                if extra:
                    output.writestr("src/private/file", b"unrelated")
            verify_zip(package, manifest, "src/")

        check(b"record")
        with self.assertRaises(ValueError):
            check(b"record", commit=b"def")
        with self.assertRaises(ValueError):
            check(b"record", extra=True)
        with self.assertRaises(ValueError):
            check(b"change")
