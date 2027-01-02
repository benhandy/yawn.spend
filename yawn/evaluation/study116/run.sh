#!/usr/bin/env bash
# Use only fixed repository fixtures. No server or database is started.
set -euo pipefail
if [[ $# != 2 || -e "$1" || -L "$1" ]]; then
  echo "Supply a fresh destination and an ISO UTC review date." >&2
  exit 2
fi
runtime=${WORKBOOK_RUNTIME:-"$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies"}
export ARTIFACT_TOOL_DOCS="$runtime/node/node_modules/@oai/artifact-tool/docs/spreadsheets"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
ln -s "$runtime/node/node_modules" "$temp/node_modules"
cp evaluation/workbook82/replay.mjs "$temp/"
python3 -m unittest evaluation.test_study116
python3 evaluation/workbook82/forms.py
mkdir "$temp/forms"
python3 evaluation/workbook82/forms.py "$temp/forms" "$2"
bash evaluation/workbook81/run.sh "$temp/workbook" --as-of "$2"
cp "$temp/workbook/participant.xlsx" "$temp/forms/"
"$runtime/node/bin/node" "$temp/replay.mjs" "$temp/forms"
python3 -m evaluation.study116.build "$temp/forms" "$1" "$2"
