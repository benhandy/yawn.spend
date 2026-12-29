"""Loopback-only static preview. No directory listings or arbitrary files."""
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type

from .build import ALLOW, build
from .demo import DEMO_PAGES, DIRECT_HEADERS, FILES, HEADERS, OUTPUT, route, verify


class Preview(ThreadingHTTPServer):
    # A cold navigation may open simultaneous connections for fonts, scripts and art.
    request_queue_size = 32
    ignore_ranges = False


class Site(BaseHTTPRequestHandler):
    timeout = 10
    demo = False

    def end_headers(self):
        for key, value in self.server.policy.items():
            self.send_header(key, value)
        super().end_headers()

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self.path.partition("?")[0]
        name = "index.html" if path == "/" else path[1:]
        inventory = ALLOW
        status = 200
        if self.demo:
            inventory = FILES - {"_headers"}
            pages = {route(key): key + ".html" for key in DEMO_PAGES}
            canonical = {"/" + name: url for url, name in pages.items()}
            canonical.update({url + "/": url for url in pages if url != "/"})
            if path in canonical:
                # Only known local paths can become redirect targets.
                self.send_response(308)
                self.send_header("Location", canonical[path])
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            name = pages.get(path, name)
        if name not in inventory:
            status, name = 404, "404.html"
        source = self.server.directory / name
        if name not in inventory or not source.is_file() or source.is_symlink():
            self.send_error(404, "Page unavailable. Return to the home page.")
            return
        body = source.read_bytes()
        # Safari probes video availability with a short byte range.
        part = None
        if not self.server.ignore_ranges and name.endswith((".mp4", ".webm")) and "Range" in self.headers:
            match = re.fullmatch(r"bytes=([0-9]{1,16})-([0-9]{0,16})", self.headers["Range"])
            if match:
                first = int(match[1])
                last = min(int(match[2] or len(body)-1), len(body)-1)
                if first > last:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{len(body)}")
                    self.end_headers()
                    return
                part = f"bytes {first}-{last}/{len(body)}"
                body = body[first:last+1]
        self.send_response(206 if part else status)
        if not self.server.ignore_ranges and name.endswith((".mp4", ".webm")):
            self.send_header("Accept-Ranges", "bytes")
        if part:
            self.send_header("Content-Range", part)
        self.send_header("Content-Type", guess_type(name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # A browser may abandon a range on seek or rotation.

    def log_message(self, *args):
        pass


class Demo(Site):
    demo = True


def preview(port, root, handler):
    server = Preview(("127.0.0.1", port), handler)
    server.directory = root
    server.policy = HEADERS if handler.demo else DIRECT_HEADERS
    return server


if __name__ == "__main__":
    import argparse
    from .build import destinations
    parser = argparse.ArgumentParser()
    parser.add_argument("--team-port", type=int, help="Local port printed by python3 demo.py")
    args = parser.parse_args()
    app, site = destinations()
    if app is None:
        if args.team_port is not None:
            parser.error("Team pairing is local only")
        verify(OUTPUT, site)
        server = preview(8772, OUTPUT, Demo)
    else:
        server = preview(8770, build(team_port=args.team_port), Site)
    server.serve_forever()
