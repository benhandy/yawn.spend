"""Build provenance, exact inventory and local-only release boundaries."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from . import build, release


class Distribution(TestCase):
    def test_reproducible_and_sealed(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / 'release'
            release.package(output)
            release.check(output)
            with self.assertRaises(ValueError):
                (output / 'extra.txt').touch()
                release.check(output)
            (output / 'extra.txt').unlink()
            linked = output / 'site.zip'
            target = linked.rename(output.parent / 'original.zip')
            linked.symlink_to(target)
            with self.assertRaises(ValueError):
                release.check(output)
            linked.unlink()
            target.rename(linked)
            root = output / 'site'
            with ZipFile(output / 'site.zip') as bundle:
                self.assertEqual(sorted(bundle.namelist()), sorted(release.FILES))
                self.assertEqual(set(bundle.namelist()), {'404.html', '_headers', 'index.html'})
                body = bundle.read('index.html')
                self.assertNotIn(b'yawn-spend-offline.zip', body)
                self.assertNotIn(b'Use offline', body)
                self.assertEqual(body, (output / 'on-device.html').read_bytes())
                self.assertEqual(body, build.render(restricted=True).encode())
            expected = {k: (root / k).read_bytes() for k in release.FILES}
            legacy = root / 'yawn-spend-offline.zip'
            legacy.write_bytes(release.archive({'on-device.html': body}))
            with self.assertRaises(ValueError):
                release.check(output)
            legacy.unlink()
            extra = root / 'private'
            extra.mkdir()
            with self.assertRaises(ValueError):
                release.verify(root, expected)
            extra.rmdir()
            (root / '_headers').unlink()
            (root / '_headers').symlink_to('404.html')
            with self.assertRaises(ValueError):
                release.verify(root, expected)
            (root / '_headers').unlink()
            (root / '_headers').write_text('/*')
            with self.assertRaises(ValueError):
                release.verify(root, expected)
            with self.assertRaises(ValueError):
                release.package(output)

    def test_distribution_is_always_restricted(self):
        with self.assertRaises(ValueError):
            build.render(hosted=True)
        self.assertEqual(dict(build.sources(restricted=True))['browserdesk/policy.py'],
                         'ALLOW_ARCHIVES = False\nPORTABLE = True\n')
        self.assertNotEqual(dict(build.sources()), dict(build.sources(restricted=True)))

    def test_runtime_pin(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / 'pyodide.js').write_text('unexpected')
            with self.assertRaisesRegex(ValueError, 'Unexpected Pyodide asset'):
                build.bundle(Path(tmp))
