"""Rehearse the candidate on disposable loopback HTTPS without a hosting account."""
import argparse
from contextlib import contextmanager, nullcontext
import json
from queue import Queue
from threading import Thread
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


LEGACY = '/yawn-spend-offline.zip'
PATHS = ('/', '/?prior=1', LEGACY, LEGACY + '?prior=1', LEGACY + '?withdrawal=1',
         '/on-device.html', '/site.zip', '/withdraw.zip', '/private/', '/inventory.json',
         '/_headers', '/login/', '/api/', '/reports/')


def probe(desk, tls, files):
    policy = dict(line.strip().split(': ', 1) for line in files['_headers'].decode().splitlines()[1:])
    for path in PATHS:
        found = path.partition('?')[0] == '/'
        expected = files['index.html' if found else '404.html']
        for method, encoding in [('GET', 'identity'), ('GET', 'gzip'), ('HEAD', 'identity')]:
            request = Request(desk + path, headers={'Accept-Encoding': encoding}, method=method)
            try:
                response = urlopen(request, context=tls, timeout=10)
            except HTTPError as error:
                response = error
            with response:
                body = response.read()
                if (response.status != (200 if found else 404) or response.url != request.full_url
                        or response.headers.get_content_type() != 'text/html'
                        or response.getheader('Set-Cookie')
                        or any(response.getheader(k) != v for k, v in policy.items())):
                    raise ValueError('Unexpected route or policy on ' + path)
                if response.getheader('Content-Encoding') == 'gzip':
                    body = gzip.decompress(body)
                if (body != (b'' if method == 'HEAD' else expected)
                        or (encoding == 'identity' and int(response.getheader('Content-Length')) != len(expected))):
                    raise ValueError('Unexpected response bytes on ' + path)


@contextmanager
def returning(desk, pin):
    command = ['node', str(build.HERE / 'returning.cjs'), desk, pin]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as child:
        replies = Queue()

        def read():
            for line in child.stdout:
                replies.put(line.strip())
            replies.put('closed')

        def visit(step, files):
            payload = dict(paused=files == release.withdrawal(), digest=release.digest(files['index.html']),
                           missing=release.digest(files['404.html']))
            print(json.dumps(payload), file=child.stdin, flush=True)
            if replies.get(timeout=60) != f'verified {step}':
                raise ValueError('Unexpected response from returning browser')

        Thread(target=read, daemon=True).start()
        try:
            yield visit
            child.stdin.close()
            if child.wait(timeout=15):
                raise ValueError('Returning browser check failed')
            print('Fresh tabs and previously visited URLs passed all five states')
        finally:
            if child.poll() is None:
                child.kill()


def check(output, browser, runner):
    with preview.preview(output, tls=True) as (tour, desk, cert, server):
        tls = ssl.create_default_context(cafile=cert)
        pem = subprocess.check_output(['openssl', 'x509', '-in', cert, '-pubkey', '-noout'])
        public_key = subprocess.check_output(['openssl', 'pkey', '-pubin', '-outform', 'DER'], input=pem)
        pin = b64encode(sha256(public_key).digest()).decode()
        active = server.snapshot[0]
        probe(desk, tls, active)
        command = ['node', str(runner), tour, desk, str(output/'site'/'index.html'), browser, pin]
        subprocess.run(command, check=True, timeout=180)
        with (returning(desk, pin) if browser == 'chromium' else nullcontext()) as visit:
            if visit:
                visit(1, active)
            # No network control endpoint. Read the sealed archives without extracting.
            for cycle in range(2):
                for archive, expected in [('withdraw.zip', release.withdrawal()), ('site.zip', active)]:
                    with ZipFile(output / archive) as bundle:
                        if sorted(bundle.namelist()) != sorted(expected):
                            raise ValueError('Unexpected recovery archive')
                        current = {name: bundle.read(name) for name in expected}
                    if current != expected:
                        raise ValueError('Recovery bytes differ from the reviewed build')
                    preview.activate(server, current)
                    probe(desk, tls, expected)
                    if visit:
                        visit(cycle * 2 + (2 if archive == 'withdraw.zip' else 3), expected)
                    print('Loopback', cycle + 1, archive, len(PATHS) * 3, 'checks passed', flush=True)
        subprocess.run(command, check=True, timeout=180)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, default=release.OUTPUT)
    cli.add_argument('--browser', default='chromium', choices=['chromium','firefox','webkit'])
    cli.add_argument('--runner', type=Path, default=build.HERE / 'hosted.cjs')
    args = cli.parse_args()
    check(args.output, args.browser, args.runner)
