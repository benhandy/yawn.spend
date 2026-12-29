"""Build the independent, network-denied analyzer. Never include it in public.demo."""
from base64 import b64encode
import ast
import gzip
import hashlib
from html import escape
import io
import json
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / 'reports' / 'on-device.html'
VERSION = '1.1.0-rc.2'
RUNTIME = HERE / 'node_modules/pyodide'
DOWNLOAD = 'yawn-spend-offline.zip'
# pyodide@314.0.8 from npm. No package manager or CDN runs in the app.
DIGESTS = {
    'pyodide.js': 'd4e1e0f06c29162eadf0c3f323c746884242b257d1faa94760442a4ac929e9a1',
    'pyodide.asm.mjs': '22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972',
    'pyodide.asm.wasm': 'e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329',
    'python_stdlib.zip': '2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28',
    'pyodide-lock.json': '5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010',
}
MODULES = {
    'browserdesk': 'engine',
    'pilot': 'finance export_advice',
    'evidence': 'tables ingest',
    'opportunities': 'drivers intake',
    'enterprise': ('watch_math watch_outlook forecast_evidence agent_math agent_sensitivity commitments intervention '
                   'close_math native_cost service_statement provider_cost provider_json invoice_math azure_invoice'),
    '': 'forecast planner',
}


def encoded(data):
    return b64encode(data).decode('ascii')


def sources(*, restricted=False):
    yield 'browserdesk/policy.py', ('ALLOW_ARCHIVES = False\n' if restricted else
                                    (HERE/'policy.py').read_text('utf-8'))
    # operations has a SQLite dependency. Only its clock is needed on this path.
    src = (ROOT / 'operations.py').read_text('utf-8')
    clock, = [f for f in ast.parse(src).body if isinstance(f, ast.FunctionDef) and f.name == 'utc']
    yield 'operations.py', 'from datetime import datetime, timezone\n' + ast.get_source_segment(src, clock)
    for package, names in MODULES.items():
        if package:
            yield package + '/__init__.py', ''
        for name in names.split():
            path = Path(package) / (name + '.py')
            text = (ROOT / path).read_text('utf-8')
            if name == 'forecast':
                # CLI transport is unavailable on purpose. Keep every math function unchanged.
                text = text.replace('from workspace_api import retry_page, workspace_days', '')
            yield path.as_posix(), text


def bundle(runtime, *, restricted=False):
    payload = {}
    for name, digest in DIGESTS.items():
        data = (runtime / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('Unexpected Pyodide asset ' + name)
        payload[name] = data
    # WebKit cannot dynamically import file-origin blobs inside a worker.
    # Link this pinned ES module as a classic worker, keeping its factory intact.
    glue = payload.pop('pyodide.asm.mjs').replace(b'import.meta.url', b'self.location.href')
    glue = glue.replace(b'export default _createPyodideModule;', b'')
    payload['worker'] = b'\n'.join((
        b'self.importScripts = () => { throw new Error("No external scripts"); };',
        payload.pop('pyodide.js'), glue, (HERE / 'bytes.js').read_bytes(), (HERE / 'worker.js').read_bytes(),
    ))
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w') as modules:
        for path, source in sources(restricted=restricted):
            modules.writestr(zipfile.ZipInfo(path), source)
    payload['engine.zip'] = archive.getvalue()
    return {name: encoded(gzip.compress(blob, compresslevel=6, mtime=0)) for name, blob in payload.items()}


def policy(script, style):
    def pin(text):
        return "'sha256-" + encoded(hashlib.sha256(text.encode()).digest()) + "'"
    return ("default-src 'none'; base-uri 'none'; form-action 'none'; connect-src 'none'; "
            "img-src data:; font-src data:; worker-src blob:; script-src 'wasm-unsafe-eval' "
            + pin(script) + "; style-src " + pin(style))


def notices():
    entries = [
        ('yawn.spend', ROOT / 'LICENSE'),
        ('Inter', ROOT / 'web/Inter-LICENSE.txt'),
        ('Pyodide · https://github.com/pyodide/pyodide/tree/314.0.8', HERE / 'licenses/pyodide.txt'),
        ('CPython · https://github.com/python/cpython/tree/v3.14.2', HERE / 'licenses/python.txt'),
        ('Expat · https://github.com/libexpat/libexpat/tree/R_2_7_3', HERE / 'licenses/expat.txt'),
        ('zlib · https://github.com/madler/zlib/tree/v1.3.1', HERE / 'licenses/zlib.txt'),
        ('Emscripten · https://github.com/emscripten-core/emscripten/tree/5.0.3',
         HERE / 'licenses/emscripten-core.txt'),
    ]
    return escape('\n\n'.join(title + '\n' + path.read_text('utf-8') for title, path in entries))


def render(runtime=RUNTIME, *, hosted=False, restricted=False):
    template = (HERE / 'page.html').read_text('utf-8')
    style = (HERE / 'style.css').read_text('utf-8').replace('@fontdata', encoded((ROOT/'web/inter.woff2').read_bytes()))
    script = '\n'.join((HERE / name).read_text('utf-8') for name in
                       ('bytes.js', 'runtime.js', 'evidence.js', 'app.js'))
    if hosted and not restricted:
        raise ValueError('Hosted builds require the distribution policy')
    body = bundle(runtime, restricted=restricted)
    if restricted:
        formats = 'CSV, TSV, JSON'
        accept = '.csv,.tsv,.json,.yawn'
        guide = ('Choose an original uncompressed UTF-8 CSV, TSV or supported JSON export. '
                 'XLSX and gzip are unavailable in this edition, including in saved reviews. '
                 'A final Total row is optional for daily CSV or TSV files.')
    else:
        formats = 'CSV, XLSX, TSV, JSON'
        accept = '.csv,.tsv,.xlsx,.json,.gz,.yawn'
        guide = ('UTF-8 CSV or TSV, flat JSON arrays, or one values-only XLSX sheet (8 MB expanded) named '
                 'Charges, Daily charges or Sheet1. A final Total row is optional. Single gzip files work for '
                 'CSV, TSV and JSON. Both compressed and expanded limits are 1 MB.')
    template = template.replace('@formats', formats).replace('@accept', accept).replace('@guide', guide)
    download = (f'<p id="offline"><a href="/{DOWNLOAD}" download>Use offline ↓</a> &nbsp; '
                'Download the app only. Unzip and open on-device.html.</p>' if hosted else '')
    template = (template.replace('@version', VERSION).replace('@download', download)
                .replace('@edition', 'Browser edition' if hosted else ('Offline edition' if restricted else 'Local research edition')))
    return (template.replace('@policy', policy(script, style)).replace('@css', style)
            .replace('@mark', encoded((ROOT / 'web/mark.svg').read_bytes()))
            .replace('@notices', notices()).replace('@app', script).replace('@runtime', json.dumps(body, separators=(',', ':'))))


def main():
    distribution = sys.argv[1:] == ['--distribution']
    runtime = Path(sys.argv[1]) if len(sys.argv) > 1 and not distribution else RUNTIME
    target = OUT.with_name('distribution.html') if distribution else OUT
    out = render(runtime, restricted=distribution).encode()
    OUT.parent.mkdir(exist_ok=True)
    target.write_bytes(out)
    print(target.name, len(out), hashlib.sha256(out).hexdigest())


if __name__ == '__main__':
    main()
