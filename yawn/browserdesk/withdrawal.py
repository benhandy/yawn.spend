"""Read-only observation of the rc.5 incident. Does not deploy, purge or follow redirects."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.parser import BytesHeaderParser
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

from .release import withdrawal

ZIP = '/yawn-spend-offline.zip'
PAUSED = withdrawal()['index.html']
OLD = {
    '8a4fbf57c2cff189962fc60bcba0bfdd5f8c2078bcef5ffaae11a99bdd165b11': 'rc.5 archive',
    'cd31e7f7cd0a280239fffa96f6dcc592dd15583472c63777a76b92ccb4ccafe4': 'rc.5 analyzer',
}
ETAGS = {'/': '"03a26239d4cdc32d210ce4f28bef82f0"', ZIP: '"7a9567a4b4b78fdb5ec2c0afd590e9bf"'}
RECORD = ('cf-ray', 'cf-cache-status', 'age', 'content-type', 'content-length', 'etag', 'cache-control')


def cases(project, retired, paused):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,56}', project):
        raise ValueError('Expected the Pages project label')
    labels = [*retired, *paused]
    if (not retired or not paused or len(set(labels)) != len(labels)
            or not all(re.fullmatch(r'[0-9a-f]{8}', x) for x in labels)):
        raise ValueError('Expected distinct retired and paused deployment prefixes')
    origin = project + '.pages.dev'
    for label in ['', *labels]:
        host = label + '.' + origin if label else origin
        for path in ('/', ZIP):
            for query in ('', '?prior=1', '?withdrawal=1'):
                yield host, label in retired, path + query, 'get'
                if not label and query != '?withdrawal=1':
                    for mode in ('head', 'range', 'conditional', 'revalidate'):
                        yield host, label in retired, path + query, mode
        for path in ('/index.html', '/index.html?prior=1', '/on-device.html', '/site.zip'):
            yield host, label in retired, path, 'get'


def verdict(retired, path, mode, status, headers, body):
    """Require positive evidence for every old URL. A cache miss elsewhere proves nothing."""
    digest = sha256(body).hexdigest()
    if digest in OLD:
        return OLD[digest]
    if not headers.get('cf-ray') or 'set-cookie' in headers or 'content-disposition' in headers:
        return 'unexpected provenance, cookie or attachment'
    if retired:
        # Cloudflare renders a different error page per request, including the visitor IP.
        if (status != 404 or headers.get_content_type() != 'text/html' or len(body) > 65536
                or b'<title>Deployment Not Found</title>' not in body):
            return 'retirement unconfirmed'
        return None
    for rule in withdrawal()['_headers'].decode().splitlines()[1:]:
        name, value = rule.strip().split(': ', 1)
        if headers.get_all(name) != [value]:
            return 'unexpected ' + name
    if path.startswith('/index.html'):
        if status != 308 or headers.get_all('location') != [path.replace('index.html', '')] or body:
            return 'unexpected redirect'
        return None
    expected = 200 if path.partition('?')[0] == '/' else 404
    if (status != expected or headers.get_content_type() != 'text/html' or 'location' in headers
            or 'content-range' in headers):
        return 'unexpected status, type or route'
    if mode == 'head':
        if body or headers.get('content-length', str(len(PAUSED))) != str(len(PAUSED)):
            return 'unexpected metadata'
    elif body != PAUSED:
        return 'unexpected content'
    return None


def probe(case):
    host, retired, path, mode = case
    url = 'https://' + host + path
    report = dict(utc=datetime.now(timezone.utc).isoformat(), url=url, mode=mode)
    with tempfile.TemporaryDirectory() as directory:
        head, data = Path(directory) / 'headers', Path(directory) / 'body'
        data.touch()  # curl may omit the output file on a bodyless 304.
        cmd = ['curl', '-q', '--proto', '=https', '--silent', '--compressed', '--connect-timeout', '8',
               '--max-time', '35', '--max-filesize', '10000000', '-D', str(head), '-o', str(data),
               '-w', '%{http_code}']
        if mode == 'head':
            cmd += ['--head', '-H', 'Accept-Encoding: identity']
        elif mode == 'range':
            cmd += ['--range', '0-63']
        elif mode == 'conditional':
            cmd += ['-H', 'If-None-Match: ' + ETAGS[path.partition('?')[0]]]
        elif mode == 'revalidate':
            cmd += ['-H', 'Cache-Control: no-cache']
        run = subprocess.run([*cmd, url], capture_output=True)
        if run.returncode:
            return dict(report, issue='curl failure ' + str(run.returncode))
        status = int(run.stdout)
        block = head.read_bytes().rstrip().split(b'\r\n\r\n')[-1]
        headers = BytesHeaderParser().parsebytes(block.partition(b'\n')[2])
        body = b'' if mode == 'head' else data.read_bytes()
        return dict(report, status=status, headers={k: headers[k] for k in RECORD if k in headers},
                    sha256=sha256(body).hexdigest() if mode != 'head' else None, size=len(body),
                    issue=verdict(retired, path, mode, status, headers, body))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project')
    parser.add_argument('--retired', nargs='+', required=True)
    parser.add_argument('--paused', nargs='+', required=True)
    args = parser.parse_args()
    with ThreadPoolExecutor(3) as workers:
        rows = list(workers.map(probe, cases(args.project, args.retired, args.paused)))
    failed = sum(bool(row['issue']) for row in rows)
    print(json.dumps(dict(scope='Observed responses only', failed=failed, checks=rows), indent=2))
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(main())
