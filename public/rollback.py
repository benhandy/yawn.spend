"""Exercise a pinned, previously approved static archive on loopback only."""
import argparse
from hashlib import sha256
from http.client import HTTPConnection
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile

from . import build, demo, serve


def previous(source, digest, site, destination):
    # Read exactly the bytes that were checked. Never extract archive-supplied paths.
    data = source.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("Previous archive does not match the independent release record")
    with ZipFile(BytesIO(data)) as bundle:
        if (sorted(bundle.namelist()) != sorted(demo.FILES)
                or sum(x.file_size for x in bundle.infolist()) > 16_000_000):
            raise ValueError("Unexpected previous static inventory or size")
        if (f'<link rel="canonical" href="{site}/">'.encode() not in bundle.read("index.html")
                or bundle.read("_headers") != (demo.OUTPUT / "_headers").read_bytes()):
            raise ValueError("Previous origin or header policy differs")
        (destination / "home").mkdir(parents=True)
        for name in demo.FILES:
            (destination / name).write_bytes(bundle.read(name))


def check(server, root):
    server.directory = root
    for name in sorted(demo.FILES):
        path = demo.route(name[:-5]) if name.endswith(".html") else "/" + name
        client = HTTPConnection(*server.server_address, timeout=10)
        try:
            client.request("GET", path)
            response = client.getresponse()
            private = name == "_headers"
            if (response.status != (404 if private else 200)
                    or response.read() != (root / ("404.html" if private else name)).read_bytes()
                    or any(response.getheader(key) != value for key, value in demo.HEADERS.items())
                    or response.getheader("Set-Cookie")):
                raise ValueError(f"Unexpected response during rollback check at {path}")
        finally:
            client.close()


def rehearse(source, digest, site):
    demo.verify(demo.OUTPUT, site)
    with TemporaryDirectory() as temporary:
        prior = Path(temporary) / "prior"
        previous(source, digest, site, prior)
        if all((prior / n).read_bytes() == (demo.OUTPUT / n).read_bytes() for n in demo.FILES):
            raise ValueError("Choose a distinct previous release")
        with serve.preview(0, demo.OUTPUT, serve.Demo) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                for root in (demo.OUTPUT, prior, demo.OUTPUT):
                    check(server, root)
                    print(root.name, len(demo.FILES), "routes checked")
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("sha256", help="Previous ZIP hash from a trusted release record")
    args = parser.parse_args()
    app, origin = build.destinations()
    if app is not None:
        parser.error("Use only the demo profile without an application origin")
    rehearse(args.archive, args.sha256, origin)
