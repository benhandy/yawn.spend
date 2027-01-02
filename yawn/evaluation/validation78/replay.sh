#!/bin/sh
# From repository root, with the Django environment installed.
set -eu
root=$(pwd)
python="$root/.venv/bin/python"
scratch=${1:-$(mktemp -d)}
if [ "$#" -eq 0 ]; then trap 'rm -rf "$scratch"' EXIT; else mkdir "$scratch"; fi
for method in baseline candidate; do
    rev=7744b3f21e1833a67842835db9aa3c15a13a646b
    if [ "$method" = candidate ]; then rev=bea0e4c50c744240f5b845353dd74d3be9e010ee; fi
    mkdir -p "$scratch/$method/private/enterprise"
    git archive "$rev" > "$scratch/archive.tar"
    tar -xf "$scratch/archive.tar" -C "$scratch/$method"
    # Settings require a socket path. Replay uses pure functions with no database.
    echo /unused > "$scratch/$method/private/enterprise/socket"
done
cp evaluation/validation78/*.py evaluation/validation78/SHA256SUMS "$scratch/"
cd "$scratch"
"$python" generate78.py
for split in validation holdout; do
    for method in baseline candidate compare; do
        echo "$split $method"
        "$python" score78.py "$split" "$method" "$method" > "$split-$method.json"
    done
done
shasum -a 256 -c "$root/evaluation/validation78/RESULTS.sha256"
"$python" - "$root/evaluation/validation78" <<'PY'
import json
import sys
from pathlib import Path

for path in Path(".").glob("*.json"):
    if json.loads(path.read_bytes()) != json.loads((Path(sys.argv[1]) / path).read_bytes()):
        raise ValueError(path)
PY
