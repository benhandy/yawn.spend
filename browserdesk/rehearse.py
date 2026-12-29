"""Rehearse the candidate on disposable loopback HTTPS without a hosting account."""
import argparse
from pathlib import Path
import subprocess
from base64 import b64encode
from hashlib import sha256
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile
import gzip
import ssl

from . import build, preview, release


def check(output, browser, runner):
    with preview.preview(output, tls=True) as (tour, desk, cert, server):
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
        # Switch inventory in-process. No remotely accessible control route.
        # Use the exact operator ZIPs, including first-launch withdrawal.
        # Never extract a member into the filesystem.
        for archive, expected_files in [('withdraw.zip', release.withdrawal()), ('site.zip', server.files)]:
            with ZipFile(output / archive) as bundle:
                if sorted(bundle.namelist()) != sorted(expected_files):
                    raise ValueError('Unexpected recovery archive')
                current = {name: bundle.read(name) for name in expected_files}
            if current != expected_files:
                raise ValueError('Recovery bytes differ from the reviewed build')
            server.files = current
            server.policy = dict(line.strip().split(': ', 1)
                                 for line in current['_headers'].decode().splitlines()[1:])
            for path, name in [('/', 'index.html'), ('/' + build.DOWNLOAD, build.DOWNLOAD),
                               ('/' + build.DOWNLOAD + '?prior=1', build.DOWNLOAD),
                               ('/private/', None)]:
                try:
                    response = urlopen(desk + path, context=tls, timeout=10)
                except HTTPError as e:
                    response = e
                with response:
                    expected = current.get(name, current['404.html'])
                    if response.status != (200 if name in current else 404) or response.read() != expected:
                        raise ValueError('Withdrawal or restore failed')
                    if any(response.getheader(k) != v for k, v in server.policy.items()):
                        raise ValueError('Unexpected response policy')
            # A previously compressed page must never survive withdrawal.
            request = Request(desk + '/?prior=1', headers={'Accept-Encoding':'gzip'})
            with urlopen(request, context=tls, timeout=10) as response:
                body = response.read()
                if response.getheader('Content-Encoding') == 'gzip':
                    body = gzip.decompress(body)
                if body != current['index.html']:
                    raise ValueError('Unexpected cached analyzer during recovery')
        print('Analyzer and download withdrawn and restored on loopback')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, default=release.OUTPUT)
    cli.add_argument('--browser', default='chromium', choices=['chromium','firefox','webkit'])
    cli.add_argument('--runner', type=Path, default=build.HERE / 'hosted.cjs')
    args = cli.parse_args()
    check(args.output, args.browser, args.runner)
