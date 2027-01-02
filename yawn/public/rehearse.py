"""Rehearse an isolated demo with temporary loopback HTTPS. No outbound requests."""
import argparse
from http.client import HTTPSConnection
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread

from . import build, demo, serve


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--built", action="store_true", help="Inspect the exact demo directory headed for review")
    args = cli.parse_args()
    with TemporaryDirectory() as work:
        root = Path(work)
        if args.built:
            app, site = build.destinations()
            if app is not None:
                cli.error("Use the standalone demo profile with no application")
            demo.verify(demo.OUTPUT, site)
        else:
            demo.OUTPUT = root / "site"
            demo.package("https://demo.studio.test")
        key, cert = root / "key.pem", root / "test.pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                        "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                        "-days", "1", "-keyout", key, "-out", cert], check=True, capture_output=True)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, key)
        with serve.preview(0, demo.OUTPUT, serve.Demo) as server:
            server.socket = tls.wrap_socket(server.socket, server_side=True)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                context = ssl.create_default_context(cafile=cert)
                for path, status, headers in [
                        ("/desktop.mp4", 206, {"Range": "bytes=0-1"}),
                        ("/mobile.webm", 416, {"Range": "bytes=999999999-"}),
                        ("/_headers", 404, {}), ("/signup/", 404, {}), ("/aster-return.txt", 200, {})]:
                    client = HTTPSConnection("127.0.0.1", server.server_port, context=context, timeout=5)
                    client.request("GET", path, headers=headers)
                    response = client.getresponse()
                    data = response.read()
                    client.close()
                    assert response.status == status
                    if status == 206:
                        assert len(data) == 2 and response.getheader("Content-Range").startswith("bytes 0-1/")
                    if status == 200:
                        assert b"-21000.00" in data and b"South" not in data
                for path, target in (("/index.html", "/"), ("/review.html", "/review"),
                                     ("/review/", "/review"), ("/access.html", "/access"),
                                     ("/login.html", None), ("/workspace/", None)):
                    client = HTTPSConnection("127.0.0.1", server.server_port, context=context, timeout=5)
                    client.request("HEAD", path)
                    response = client.getresponse()
                    assert response.status == (308 if target else 404)
                    assert response.getheader("Location") == target and not response.read()
                    assert all(response.getheader(k) == v for k, v in demo.HEADERS.items())
                    assert response.getheader("Set-Cookie") is None
                    client.close()
                # Keep the raw range checks above. Then exercise the player under
                # the HTTP 200 full-body behaviour observed on static Pages.
                server.ignore_ranges = True
                subprocess.run(["node", "public/demo-check.cjs", str(server.server_port)], check=True, timeout=180)
            finally:
                server.shutdown()
                thread.join()
        if args.built:
            demo.verify(demo.OUTPUT, site)


if __name__ == "__main__":
    main()
