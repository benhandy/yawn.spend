"""A restore must use a distinct, pinned, same-origin release and exact inventory."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from zipfile import ZipFile

from . import demo, rollback


class StaticRollback(TestCase):
    def test_rehearsal_refuses_mixed_or_unpinned_releases(self):
        site = "https://demo.studio.test"
        with TemporaryDirectory() as work, mock.patch.object(demo, "OUTPUT", Path(work)/"current"):
            root = demo.package(site)
            prior = Path(work)/"prior.zip"

            def write(files=demo.FILES, **overrides):
                with ZipFile(prior, "w") as bundle:
                    for name in files | overrides.keys():
                        bundle.writestr(name, overrides[name] if name in overrides else (root / name).read_bytes())
                return sha256(prior.read_bytes()).hexdigest()

            digest = write()
            self.assertRaisesRegex(ValueError, "distinct", rollback.rehearse, prior, digest, site)
            for name, data, reason in [
                    ("../private.txt", b"unrelated", "inventory"),
                    ("index.html", b"wrong site", "origin"),
                    ("_headers", b"", "header policy")]:
                with self.subTest(name=name):
                    changed = write(**{name: data})
                    self.assertRaisesRegex(ValueError, reason, rollback.rehearse, prior, changed, site)
            old = write(**{"review.html": b"Earlier rehearsal"})
            self.assertRaisesRegex(ValueError, "release record", rollback.rehearse, prior, digest, site)
            rollback.rehearse(prior, old, site)
            direct = demo.policy(demo.DIRECT_HEADERS).encode()
            for files, headers in [(demo.DIRECT_FILES, (root / "_headers").read_bytes()), (demo.FILES, direct)]:
                digest = write(files, _headers=headers)
                self.assertRaisesRegex(ValueError, "header policy", rollback.rehearse, prior, digest, site)
            old = write(demo.DIRECT_FILES, _headers=direct)
            rollback.rehearse(prior, old, site)
            demo.verify(root, site)
