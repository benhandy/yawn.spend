"""Build a closed analyzer tree plus a separate operator record. No publish command."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from . import build

OUTPUT = build.ROOT / 'reports' / 'analyzer-release'
FILES = frozenset({'index.html', build.DOWNLOAD, '404.html', '_headers'})
MISSING = (b'<!doctype html><html lang="en"><meta charset="utf-8"><title>Page unavailable</title>'
           b'<h1>Page unavailable</h1><a href="/">Open the analyzer</a></html>')

def withdrawal():
    """A first launch has no safe predecessor. Remove the app and the download."""
    page = (b'<!doctype html><html lang="en"><meta charset="utf-8"><title>Review paused</title>'
            b'<h1>Review paused</h1><p>The analyzer is unavailable. Do not open earlier '
            b'downloads until you have checked the project release notes.</p></html>')
    return {'index.html': page, '404.html': page,
            '_headers': (b"/*\n  Cache-Control: no-store\n  Referrer-Policy: no-referrer\n"
                         b"  Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; "
                         b"base-uri 'none'; form-action 'none'\n")}


def digest(blob):
    return sha256(blob).hexdigest()


def headers(document):
    policy, = re.findall(r'http-equiv="Content-Security-Policy" content="([^"]+)"', document)
    return {
        'Content-Security-Policy': policy + "; frame-ancestors 'none'; object-src 'none'",
        'Cache-Control': 'no-store, no-transform',
        'X-Frame-Options': 'DENY',
        'Referrer-Policy': 'no-referrer',
        'X-Content-Type-Options': 'nosniff',
        'X-Robots-Tag': 'noindex, nofollow',
        'Cross-Origin-Opener-Policy': 'same-origin',
        'Cross-Origin-Resource-Policy': 'same-origin',
        'Permissions-Policy': ('camera=(), microphone=(), geolocation=(), payment=(), '
                               'clipboard-read=(), clipboard-write=()'),
    }


def archive(files):
    stream = io.BytesIO()
    with ZipFile(stream, 'w') as bundle:
        for name, content in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=6)
    return stream.getvalue()


def assets():
    offline = build.render(restricted=True).encode()
    hosted = build.render(hosted=True, restricted=True)
    rules = headers(hosted)
    config = '/*\n' + ''.join(f'  {name}: {value}\n' for name, value in rules.items())
    files = {'index.html': hosted.encode(), '404.html': MISSING,
             build.DOWNLOAD: archive({build.OUT.name: offline}), '_headers': config.encode()}
    if (files.keys() != FILES or any(len(b) > 25 * 1024**2 for b in files.values())
            or any(len(line) > 2000 for line in config.splitlines())):
        raise ValueError('Unexpected file, header or size')
    return files, offline


def inventory(files, offline):
    lock = json.loads((build.HERE / 'package-lock.json').read_bytes())
    packages = {key.removeprefix('node_modules/'): {k: item[k] for k in ('version', 'integrity', 'license')}
                for key, item in lock['packages'].items() if key}
    return dict(version=build.VERSION, algorithm='SHA-256', billingFormats=['csv', 'tsv', 'json', 'xlsx', 'csv.gz', 'tsv.gz', 'json.gz'],
                readerAssets=build.READER_DIGESTS,
                files={k: dict(bytes=len(v), sha256=digest(v)) for k, v in files.items()},
                offline=digest(offline), npm=packages, runtimeAssets=build.DIGESTS,
                modules={path: digest(code.encode()) for path, code in build.sources(restricted=True)},
                shipped=['Pyodide 314.0.8', 'CPython 3.14.2', 'Emscripten 5.0.3',
                         'Expat 2.7.3', 'zlib 1.3.1', 'Inter', 'yawn.spend',
                         'pako 3.0.3', 'saxes 6.0.0', 'xmlchars 2.2.0'], buildOnly=['@types/emscripten', 'ws'])


def verify(root, expected):
    if (root.is_symlink() or not root.is_dir() or set(p.name for p in root.iterdir()) != FILES
            or expected.keys() != FILES):
        raise ValueError('Unexpected analyzer inventory')
    for name, data in expected.items():
        path = root / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size != len(data) or path.read_bytes() != data:
            raise ValueError('Mismatched analyzer asset ' + name)


def package(output=OUTPUT):
    files, offline = assets()
    if output.exists() or output.is_symlink():
        raise ValueError('Use a clean output directory for this release.')
    output.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / 'candidate'
        root = stage / 'site'
        root.mkdir(parents=True)
        for name, data in files.items():
            (root / name).write_bytes(data)
        verify(root, files)
        (stage / build.OUT.name).write_bytes(offline)
        (stage / 'inventory.json').write_text(json.dumps(inventory(files, offline), indent=2, sort_keys=True)+'\n')
        (stage / 'site.zip').write_bytes(archive(files))
        (stage / 'withdraw.zip').write_bytes(archive(withdrawal()))
        stage.rename(output)


def check(output=OUTPUT):
    expected = {'site', build.OUT.name, 'site.zip', 'withdraw.zip', 'inventory.json'}
    if (output.is_symlink() or not output.is_dir() or {p.name for p in output.iterdir()} != expected
            or any(p.is_symlink() or not p.is_file() for p in output.iterdir() if p.name != 'site')):
        raise ValueError('Unexpected release envelope')
    files, offline = assets()
    verify(output / 'site', files)
    if ((output / 'withdraw.zip').read_bytes() != archive(withdrawal()) or
            (output / build.OUT.name).read_bytes() != offline or
            json.loads((output / 'inventory.json').read_bytes()) != inventory(files, offline) or
            (output / 'site.zip').read_bytes() != archive(files)):
        raise ValueError('Release does not match this source tree')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--output', type=Path, default=OUTPUT)
    opts = parser.parse_args()
    (check if opts.check else package)(opts.output)
    for path in sorted(opts.output.iterdir()):
        if path.is_file():
            print(digest(path.read_bytes()), path.name)
