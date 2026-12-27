"""Rehearse an isolated demo with temporary loopback HTTPS. No outbound requests."""
from http.client import HTTPSConnection
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread

from . import demo, serve


def main():
    site = "https://demo.studio.test"
    with TemporaryDirectory() as work:
        root = Path(work)
        demo.OUTPUT = root / "site"
        demo.package(site)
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
                subprocess.run(["node", "public/demo-check.cjs", str(server.server_port)], check=True, timeout=180)
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
