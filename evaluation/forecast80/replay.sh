#!/bin/sh
# From the repository root. Requires Git history, Python 3.11+ and shasum.
set -eu
export LC_ALL=C
src="$PWD/evaluation/forecast80"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch/baseline" "$scratch/frozen/evaluation"
git archive 61423ddf1f35b0857012b5ee1950cd3d7e4352a2 > "$scratch/baseline.tar"
tar -xf "$scratch/baseline.tar" -C "$scratch/baseline"
git show 7d318077101e34a15776db89ed5a9ed2222a78be:evaluation/challenger80.py > "$scratch/frozen/evaluation/challenger80.py"
cp "$src"/generate.py "$src"/score.py "$src"/replay.py "$src"/PROTOCOL.md "$src"/SHA256SUMS "$scratch"
cd "$scratch"
echo "9773c4aab1b6cbab76841c4dbcd26deac9ee4192970ab956561d911c20c352e7  frozen/evaluation/challenger80.py" | shasum -a 256 -c -
export PYTHONPATH="$scratch/frozen:$scratch/baseline"
python3 generate.py
shasum -a 256 -c SHA256SUMS
for split in validation holdout; do
    python3 score.py "$split" > "$split.json"
    cmp "$src/$split.json" "$split.json"
    echo "$split replay matched"
done
