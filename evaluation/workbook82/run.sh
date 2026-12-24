#!/usr/bin/env bash
# From the repository root, with pinned enterprise dependencies installed.
set -euo pipefail
if [[ $# -ne 2 || -e "$1" || -L "$1" ]]; then
  echo 'Supply a new output directory and an ISO UTC reference day.' >&2
  exit 2
fi
runtime=${WORKBOOK_RUNTIME:-"$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies"}
export ARTIFACT_TOOL_DOCS="$runtime/node/node_modules/@oai/artifact-tool/docs/spreadsheets"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
ln -s "$runtime/node/node_modules" "$temp/node_modules"
cp evaluation/workbook82/replay.mjs "$temp/"
mkdir -p "$1"
out=$(cd "$1" && pwd)
python3 evaluation/workbook82/forms.py
python3 evaluation/workbook82/forms.py "$out" "$2"
bash evaluation/workbook81/run.sh "$temp/control" --as-of "$2"
cp "$temp/control/participant.xlsx" "$out/"
"$runtime/node/bin/node" "$temp/replay.mjs" "$out"
for form in A B C D; do
  mv "$out/$form.json" "$out/.proof/"
  if [[ -f "$out/$form/current.xlsx.inspect.ndjson" ]]; then
    mv "$out/$form/current.xlsx.inspect.ndjson" "$out/.proof/$form.inspect.ndjson"
  fi
done
python3 -m evaluation.workbook82.check "$out" "$2"
