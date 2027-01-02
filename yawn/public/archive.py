"""Produce a deterministic ZIP from the verified demo only. No publication step."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from . import build, demo


def archive(root, site, output):
    demo.verify(root, site)
    # Archive the expected bytes, never extra files that appear during packaging.
    items = demo.contents(site)
    with ZipFile(output, "x") as bundle:
        for name, content in sorted(items.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            bundle.writestr(entry, content, compress_type=ZIP_DEFLATED)
    return sha256(output.read_bytes()).hexdigest()


if __name__ == "__main__":
    app, origin = build.destinations()
    if app is not None:
        raise SystemExit("Set the demo profile and site origin. Leave the app origin unset.")
    dest = Path(demo.OUTPUT).with_suffix(".zip")
    print(archive(demo.OUTPUT, origin, dest), dest)
