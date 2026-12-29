"""Rehearse the candidate on disposable loopback HTTPS without a hosting account."""
import argparse
from pathlib import Path
import subprocess
from base64 import b64encode
from hashlib import sha256
from urllib.error import HTTPError
from urllib.request import urlopen
import ssl

from . import build, preview, release


def check(output, browser, runner):
    with preview.preview(output, tls=True) as (tour, desk, cert):
        tls = ssl.create_default_context(cafile=cert)
        pem = subprocess.check_output(['openssl', 'x509', '-in', cert, '-pubkey', '-noout'])
        public_key = subprocess.check_output(['openssl', 'pkey', '-pubin', '-outform', 'DER'], input=pem)
        pin = b64encode(sha256(public_key).digest()).decode()
        for path in ('/_headers', '/login/', '/api/', '/reports/', '/private/', '/inventory.json'):
            try:
                urlopen(desk + path, context=tls, timeout=10)
            except HTTPError as e:
                if e.code != 404 or e.read() != release.MISSING:
                    raise
            else:
                raise ValueError('Unexpected route in release')
        subprocess.run(['node', str(runner), tour, desk, str(output/'site'/build.DOWNLOAD), browser, pin],
                       check=True, timeout=180)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, default=release.OUTPUT)
    cli.add_argument('--browser', default='chromium', choices=['chromium','firefox','webkit'])
    cli.add_argument('--runner', type=Path, default=build.HERE / 'hosted.cjs')
    args = cli.parse_args()
    check(args.output, args.browser, args.runner)
