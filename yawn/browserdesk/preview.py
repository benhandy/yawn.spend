"""Two isolated, loopback-only previews. Never write a modified public demo."""
import argparse
from contextlib import contextmanager
import gzip
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread

from public import demo, serve
from . import release


def activate(server, files):
    """Replace policy, body and compression together, even during an in-flight request."""
    policy = dict(line.strip().split(': ', 1) for line in files['_headers'].decode().splitlines()[1:])
    server.snapshot = files, policy, gzip.compress(files['index.html'], mtime=0)


class Analyzer(BaseHTTPRequestHandler):
    timeout = 10

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self.path.partition("?")[0]
        files, policy, compressed = self.server.snapshot
        found = path == "/"
        body = files['index.html' if found else '404.html']
        self.send_response(200 if found else 404)
        for key, value in policy.items():
            self.send_header(key, value)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        if found:
            self.send_header("Vary", "Accept-Encoding")
            if "gzip" in (e.strip() for e in self.headers.get("Accept-Encoding", "").split(",")):
                body = compressed
                self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "GET":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def log_message(self, *args):
        pass


def overlay(directory, origin):
    """Keep the original hero intact and explain the boundary in supporting pages."""
    assets = demo.contents("https://yawn-spend-demo.pages.dev")
    # The paired loopback preview really does open the file analyzer.
    assets["index.html"] = demo.home_copy(assets["index.html"].decode(), sample=False).encode()
    action = (f'<a class="primary" href="{origin}/" target="_blank" rel="noopener noreferrer">'
              'Analyze your bill →</a>')
    def transition(copy):
        return ('<section id="private-review"><h2>On your device</h2>'
                f'<div><p>{copy}</p>{action}</div></section>')
    links = {
        "index.html": ('class="primary" href="/review"', f'class="primary" href="{origin}/"'),
        "review.html": ('<section id="more">', transition(
            'Ready to check your own figures? Open the separate analyzer. Your files stay on this device.'
        ) + '<section id="more">'),
        "access.html": ('<section><h2>Review the evidence</h2>', transition(
            'For a personal review, choose files in the browser analyzer. No account or team workspace required.'
        ) + '<section><h2>Review the evidence</h2>'),
        "guide.html": ('<section id="formats">', transition(
            'For a personal review, choose one or two de-identified daily exports in the separate analyzer. '
            'See the analyzer for supported text, XLSX and gzip layouts. The steps below cover the team demo.'
        ) + '<section id="formats">'),
        "trust.html": ('<section><h2>What stays here?</h2>', transition(
            'The separate analyzer processes bills in your browser. The host can see page '
            'requests. Clear removes the open review. Saved files are unencrypted and remain on your device.'
        ) + '<section><h2>What stays here?</h2>'),
    }
    for name, (before, after) in links.items():
        if assets[name].count(before.encode()) != 1:
            raise ValueError("Review the public transition before continuing")
        assets[name] = assets[name].replace(before.encode(), after.encode())
    for name, content in assets.items():
        target = directory / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(content)


@contextmanager
def preview(output=release.OUTPUT, *, ports=(0, 0), tls=False):
    release.check(output)
    files = {name: (output / 'site' / name).read_bytes() for name in release.FILES}
    with TemporaryDirectory() as stage, serve.Preview(("127.0.0.1", ports[1]), Analyzer) as desk:
        path = Path(stage)
        activate(desk, files)
        protocol = "https" if tls else "http"
        origin = f"{protocol}://127.0.0.1:{desk.server_port}"
        overlay(path / "demo", origin)
        cert = None
        with serve.preview(ports[0], path / "demo", serve.Demo) as tour:
            if tls:
                cert, key = str(path / 'cert.pem'), str(path / 'key.pem')
                subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                                "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                                "-days", "1", "-keyout", key, "-out", cert], check=True, capture_output=True)
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.load_cert_chain(cert, key)
                for server in (tour, desk):
                    server.socket = ctx.wrap_socket(server.socket, server_side=True)
            threads = [Thread(target=s.serve_forever, daemon=True) for s in (tour, desk)]
            for thread in threads:
                thread.start()
            try:
                yield f"{protocol}://127.0.0.1:{tour.server_port}", origin, cert, desk
            finally:
                for server in (tour, desk):
                    server.shutdown()
                for thread in threads:
                    thread.join()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=release.OUTPUT)
    args = parser.parse_args()
    with preview(args.output, ports=(8790, 8791)) as sites:
        print('Demo preview and analyzer', *sites[:2], flush=True)
        Event().wait()
