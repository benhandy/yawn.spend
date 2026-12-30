import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from . import build


class Release(TestCase):
    def test_all_public_briefs_describe_fixture_scope_without_attesting_to_an_upload(self):
        _, generated = build.render("https://app.studio.test", "https://studio.test")
        briefs = {key: text for key, text in generated.items() if key.endswith(".txt")}
        self.assertEqual(set(briefs), {"aster.txt", "aster-enterprise.txt", "aster-return.txt"})
        for key, text in briefs.items():
            with self.subTest(brief=key):
                self.assertIn("Same accounts and providers in both fictional exports.", text)
                self.assertIn("Completeness and payment status are unknown.", text)
                self.assertNotRegex(text, r"(?i)uploader|South|Harbor|North")


    @mock.patch.dict(os.environ, YAWN_SITE_PROFILE="release", YAWN_APP_ORIGIN="https://app.studio.test",
                     YAWN_SITE_ORIGIN="https://studio.test")
    def test_team_links_never_reach_release(self):
        with self.assertRaises(ValueError):
            build.build(team_port=58069)

    def test_local_team_requires_explicit_port(self):
        with TemporaryDirectory() as root, mock.patch.object(build, "OUTPUT", Path(root)):
            page = build.build(team_port=54321) / "review.html"
            self.assertIn('href="http://127.0.0.1:54321/demo/?pair=12"', page.read_text())
            build.build()
            self.assertNotIn('id="continue-team"', page.read_text())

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
                self.assertNotIn("data-whole-clip", html)
                self.assertNotRegex(html, r"localhost|127\.0\.0\.1|@app|type=.file")
            self.assertIn('href="https://app.studio.test/signup/"', (site / "review.html").read_text())

    @mock.patch.dict(os.environ, YAWN_SITE_PROFILE="release", YAWN_APP_ORIGIN="https://app.studio.test",
                     YAWN_SITE_ORIGIN="https://studio.test")
    def test_only_reviewed_links_controls_and_sources_reach_the_paired_build(self):
        files, generated = build.render(*build.destinations())
        with TemporaryDirectory() as temp, mock.patch.object(build, "OUTPUT", Path(temp)/"site"):
            for bad in ('<form></form>', '<input type="file">', '<textarea></textarea>', '<script>go()</script>',
                        '<script src="https://app.studio.test/login/"></script>',
                        '<a href="https://app.studio.test/preview/">Preview</a>',
                        '<a href="https://app.studio.test/login/?extra">Sign in</a>',
                        '<a href="/guide.html#unknown">Help</a>'):
                changed = generated | {"review.html": generated["review.html"] + bad}
                with self.subTest(bad=bad), mock.patch.object(build, "render", return_value=(files, changed)):
                    self.assertRaises(ValueError, build.build)
                    self.assertFalse(build.OUTPUT.exists())
            for paths in (files | {"unexpected.svg": files["mark.svg"]}, files | {"mark.svg": Path(__file__)}):
                with mock.patch.object(build, "render", return_value=(paths, generated)):
                    self.assertRaises(ValueError, build.build)
                    self.assertFalse(build.OUTPUT.exists())

    def test_reject_symlinked_file_and_ancestor_even_if_the_target_is_approved(self):
        with TemporaryDirectory(dir=build.ROOT) as folder:
            target = Path(folder) / "mark.svg"
            target.symlink_to(build.WEB / "mark.svg")
            self.assertRaises(ValueError, build.checked_source, target)
            alias = Path(folder) / "alias"
            alias.symlink_to(build.WEB, target_is_directory=True)
            self.assertRaises(ValueError, build.checked_source, alias / "mark.svg")

    def test_interrupted_staging_or_replacement_preserves_the_previous_build(self):
        with TemporaryDirectory() as temp, mock.patch.object(build, "OUTPUT", Path(temp)/"site"):
            site = build.build()
            original = {name: (site / name).read_bytes() for name in build.ALLOW}
            rename = Path.rename

            def interrupted(path, destination):
                if path.name == "site" and destination == site:
                    raise OSError("interrupted")
                return rename(path, destination)

            for fault in (mock.patch.object(Path, "write_bytes", side_effect=OSError("interrupted")),
                          mock.patch.object(Path, "rename", interrupted)):
                with fault:
                    self.assertRaises(OSError, build.build)
                self.assertEqual({name: (site / name).read_bytes() for name in build.ALLOW}, original)
            (site / "notes.txt").write_text("keep")
            self.assertRaises(ValueError, build.build)
            self.assertEqual((site / "notes.txt").read_text(), "keep")

    @mock.patch.dict(os.environ, YAWN_SITE_PROFILE="release", YAWN_SITE_ORIGIN="https://studio.test")
    def test_no_implicit_fallback(self):
        for bad in ("", "https://studio.test", "http://app.test", "https://a.test/", "https://127.0.0.1",
                    "https://a.localhost", "https://app.test/path", "https://name@demo.test"):
            with self.subTest(bad=bad), mock.patch.dict(os.environ, YAWN_APP_ORIGIN=bad):
                self.assertRaises(ValueError, build.destinations)


class PublicDemo(TestCase):
    def test_disconnected_build_and_inventory(self):
        from . import demo
        with TemporaryDirectory() as tmp, mock.patch.object(demo, "OUTPUT", Path(tmp)/"candidate"), \
                mock.patch.dict(os.environ, {"YAWN_SITE_PROFILE": "demo",
                                             "YAWN_SITE_ORIGIN": "https://demo.studio.test"}, clear=True):
            root = build.build()
            self.assertEqual({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}, demo.FILES)
            home = (root/"index.html").read_text()
            self.assertIn('href="/review">Explore a sample bill <span aria-hidden="true">→</span>', home)
            self.assertIn("See what changed on a company’s AI bill and trace every dollar back to its source.", home)
            self.assertNotIn("Upload a file to compare", home)
            self.assertNotIn('type="file"', (root/"review.html").read_text())
            self.assertIn('href="/access">Workspace', (root/"index.html").read_text())
            self.assertIn("291000.00", (root/"aster-return.txt").read_text())
            self.assertNotIn("South", (root/"aster-return.txt").read_text())
            self.assertIn("https://demo.studio.test/review</loc>", (root/"sitemap.xml").read_text())
            self.assertRaises(ValueError, build.build)
            extra = root/"unrelated.txt"
            extra.write_text("unexpected")
            self.assertRaises(ValueError, demo.verify, root, "https://demo.studio.test")
            extra.unlink()
            (root/"film.js").write_text("unexpected")
            self.assertRaises(ValueError, demo.verify, root, "https://demo.studio.test")
            os.environ["YAWN_APP_ORIGIN"] = "https://app.studio.test"
            self.assertRaises(ValueError, build.destinations)

    def test_demo_rejects_external_resource_or_input(self):
        from . import demo
        for bad in ['<input type="file">', '<script src="https://outside.test/script"></script>',
                    '<a href="/login/">Login</a>', '<a href="/guide#unknown">Help</a>']:
            with self.subTest(bad=bad), mock.patch.object(demo, 'render', wraps=build.render) as render:
                def changed(app, site):
                    files, pages = build.render(app, site)
                    pages["index.html"] += bad
                    return files, pages
                render.side_effect = changed
                self.assertRaises(ValueError, demo.contents, "https://demo.studio.test")

    def test_reproducible_static_archive(self):
        from base64 import b64encode
        from zipfile import ZipFile
        from . import archive, demo

        with TemporaryDirectory() as tmp, mock.patch.object(demo, "OUTPUT", Path(tmp)/"site"):
            site = "https://demo.studio.test"
            root = demo.package(site)
            one, two = Path(tmp)/"one.zip", Path(tmp)/"two.zip"
            self.assertEqual(archive.archive(root, site, one), archive.archive(root, site, two))
            with ZipFile(one) as bundle:
                self.assertEqual(set(bundle.namelist()), demo.FILES)
                self.assertLessEqual(sum(i.file_size for i in bundle.infolist()), 16_000_000)
                self.assertIn(b"form-action 'none'", bundle.read("_headers"))
                self.assertIn(b"connect-src 'none'", bundle.read("_headers"))
                self.assertNotIn("blob:", demo.policy(demo.DIRECT_HEADERS))
                self.assertIn(b"media-src 'self' blob:", bundle.read("_headers"))
                self.assertIn(b'href="/review"', bundle.read("index.html"))
                self.assertIn(b'<noscript><a href="/desktop.mp4"', bundle.read("index.html"))
                for page in demo.DEMO_PAGES:
                    html = bundle.read(page + ".html")
                    self.assertEqual(b"<video data-whole-clip" in html, page == "index")
                    self.assertEqual(b"content=\"media-src 'self'\"" in html, page != "index")
                for name in demo.CLIPS:
                    raw = build.asset_paths()[name].read_bytes()
                    self.assertEqual(bundle.read(name), raw)
                    self.assertEqual(bundle.read(name + ".js"), b'export default "' + b64encode(raw) + b'";\n')
            self.assertRaises(ValueError, archive.archive, root, "https://other.test", Path(tmp)/"bad.zip")


class ReviewNavigation(TestCase):
    def test_slash_redirect_is_limited_to_demo_pages(self):
        from http.client import HTTPConnection
        from threading import Thread
        from .serve import Demo, preview

        with TemporaryDirectory() as folder, preview(0, Path(folder), Demo) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                for path, expected in [("/review/?test", 308), ("/unknown/", 404)]:
                    client = HTTPConnection(*server.server_address, timeout=5)
                    client.request("GET", path)
                    response = client.getresponse()
                    self.assertEqual(response.status, expected)
                    self.assertEqual(response.getheader("Location"), "/review" if expected == 308 else None)
                    response.read()
                    client.close()
            finally:
                server.shutdown()
                thread.join()
