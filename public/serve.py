"""Loopback-only static preview. No directory listings or arbitrary files."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type

from .build import ALLOW, build


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        name = "index.html" if self.path == "/" else self.path[1:]
        source = directory / name
        if name not in ALLOW or not source.is_file() or source.is_symlink():
            self.send_error(404, "Page unavailable. Return to the home page.")
            return
        body = source.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", guess_type(name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; "
                         "form-action 'none'; object-src 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    directory = build()
    ThreadingHTTPServer(("127.0.0.1", 8770), Site).serve_forever()
