"""Make one synthetic-only operator check, separate from both distributable editions."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from . import build, release


def diagnostic(offline):
    folder = build.ROOT / "examples/enterprise-v1"
    samples = {
        "previous.csv.gz": gzip.compress((folder / "previous.csv").read_bytes(), mtime=0),
        "current.xlsx": (folder / "current.xlsx").read_bytes(),
        "next.csv": (folder / "next.csv").read_bytes(),
    }
    script = (build.HERE / "device.js").read_text(encoding="utf-8").replace(
        '"@examples"', json.dumps({name: build.encoded(data) for name, data in samples.items()}))
    pin = build.encoded(hashlib.sha256(script.encode()).digest())
    page = offline.decode()
    marker = "script-src 'wasm-unsafe-eval'"
    if page.count(marker) != 1 or page.count("</body>") != 1:
        raise ValueError("Inspect analyzer document and script policy")
    # Leave the linked worker, production script and styling intact. The UI is
    # hidden and inert so that this file cannot invite personal data selection.
    page = page.replace(marker, f"{marker} 'sha256-{pin}'")
    page = page.replace("Review a bill ·", "Device check ·")
    intro = "<div hidden inert>"
    check = f"""</div>
<header><strong><img width="30" height="28" alt="" src="data:image/svg+xml;base64,{build.encoded((build.ROOT/'web/mark.svg').read_bytes())}">yawn.spend</strong>Device check</header>
<main>
<section class="lined">
<p class="eyebrow">Synthetic files only · {build.VERSION}</p>
<h1 id="outcome" tabindex="-1">Check this device</h1>
<p id="explanation" role="status">Open this file in a browser with JavaScript enabled. Document previews may not run the check.</p>
<div class="actions"><button id="run" class="primary" disabled>Run check →</button></div>
<ol id="stepsDone"></ol>
</section>
<details><summary>What does this test?</summary>
<p>This copy runs the analyzer with built-in fictional bills. No uploads, tracking or saved results. Times include any time spent in another app. The test prepares files in memory. Check the actual file picker, downloads and reopening separately.</p>
<p>Offline source SHA-256</p><code>{release.digest(offline)}</code>
</details>
</main><script>{script}</script>"""
    return page.replace("<body>", "<body>"+intro).replace("</body>", check+"</body>").encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--release", type=Path, default=release.OUTPUT)
    cli.add_argument("--output", type=Path, default=build.OUT.with_name("device-check.html"))
    args = cli.parse_args()
    if args.output.resolve().is_relative_to(args.release.resolve()):
        cli.error("Keep the diagnostic outside the release directory")
    release.check(args.release)
    result = diagnostic((args.release / build.OUT.name).read_bytes())
    with args.output.open("xb") as stream:
        stream.write(result)
    print(release.digest(result), args.output.name)
