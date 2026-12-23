import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from . import build


class Release(TestCase):
    @mock.patch.dict(os.environ, YAWN_SITE_PROFILE="release", YAWN_APP_ORIGIN="https://app.studio.test",
                     YAWN_SITE_ORIGIN="https://studio.test")
    def test_separate_static_site(self):
        with TemporaryDirectory() as root, mock.patch.object(build, "OUTPUT", Path(root)):
            site = build.build()
            self.assertEqual({p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}, build.ALLOW)
            for page in site.glob("*.html"):
                html = page.read_text()
                self.assertIn('href="https://app.studio.test/login/"', html)
                self.assertIn('rel="canonical"', html)
                self.assertNotRegex(html, r"localhost|127\.0\.0\.1|@app|type=.file")
            self.assertIn('href="https://app.studio.test/signup/"', (site / "review.html").read_text())

    @mock.patch.dict(os.environ, YAWN_SITE_PROFILE="release", YAWN_SITE_ORIGIN="https://studio.test")
    def test_no_implicit_fallback(self):
        for bad in ("", "https://studio.test", "http://app.test", "https://a.test/", "https://127.0.0.1",
                    "https://a.localhost", "https://app.test/path", "https://name@demo.test"):
            with self.subTest(bad=bad), mock.patch.dict(os.environ, YAWN_APP_ORIGIN=bad):
                self.assertRaises(ValueError, build.destinations)
