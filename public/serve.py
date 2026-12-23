"""Loopback-only static preview. No directory listings or arbitrary files."""
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type

from .build import ALLOW, build


class Preview(ThreadingHTTPServer):
    # A cold navigation may open simultaneous connections for fonts, scripts and art.
    request_queue_size = 32


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        name = "index.html" if self.path == "/" else self.path[1:]
        source = directory / name
        if name not in ALLOW or not source.is_file() or source.is_symlink():
            self.send_error(404, "Page unavailable. Return to the home page.")
            return
        body = source.read_bytes()
        # Safari probes video availability with a short byte range.
        part = None
        if name.endswith((".mp4", ".webm")) and "Range" in self.headers:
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
        self.send_response(206 if part else 200)
        if name.endswith((".mp4", ".webm")):
            self.send_header("Accept-Ranges", "bytes")
        if part:
            self.send_header("Content-Range", part)
        self.send_header("Content-Type", guess_type(name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; "
                         "form-action 'none'; object-src 'none'; base-uri 'none'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # A browser may abandon a range on seek or rotation.

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    directory = build()
    Preview(("127.0.0.1", 8770), Site).serve_forever()
