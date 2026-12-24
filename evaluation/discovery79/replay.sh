#!/bin/sh
# Invoke from repository root with the enterprise environment installed.
set -eu
root=$(pwd)
python="$root/.venv/bin/python"
scratch=${1:-$(mktemp -d)}
if [ "$#" -eq 0 ]; then trap 'rm -rf "$scratch"' EXIT; else mkdir "$scratch"; fi
for method in baseline candidate; do
    rev=dffa5fd4dcd2b8affd50981661ac63628dd1e540
    if [ "$method" = candidate ]; then rev=bce05b7be23edfbf5f7dd61ba5f4ae6abd75f4ec; fi
    mkdir -p "$scratch/$method/private/enterprise"
    git archive "$rev" > "$scratch/archive.tar"
    tar -xf "$scratch/archive.tar" -C "$scratch/$method"
    echo /unused > "$scratch/$method/private/enterprise/socket"
done
src="$root/evaluation/discovery79"
cp "$src"/generate.py "$src"/score.py "$src"/SHA256SUMS "$src"/replay.sh "$src"/PROTOCOL.md "$scratch/"
cd "$scratch"
"$python" generate.py
shasum -a 256 -c SHA256SUMS
for split in validation holdout; do
    for method in baseline candidate; do
        echo "$split $method"
        "$python" score.py "$split" "$method" > "$split-$method.raw"
    done
    "$python" score.py "$split" compare > "$split.json"
    if [ -f "$src/$split.json" ]; then cmp "$src/$split.json" "$split.json"; fi
done
