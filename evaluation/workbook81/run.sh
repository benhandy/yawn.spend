#!/usr/bin/env bash
# Run from the repository root. The generated workbooks stay outside source control.
set -euo pipefail
if [[ $# -ne 1 && ( $# -ne 3 || ${2:-} != --as-of ) ]]; then
  echo "usage: bash evaluation/workbook81/run.sh OUTPUT_DIRECTORY [--as-of YYYY-MM-DD]" >&2
  exit 2
fi
runtime=${WORKBOOK_RUNTIME:-"$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies"}
export ARTIFACT_TOOL_DOCS="$runtime/node/node_modules/@oai/artifact-tool/docs/spreadsheets"
if [[ ! -r "$ARTIFACT_TOOL_DOCS/API_QUICK_START.md" ]]; then
  echo "Set WORKBOOK_RUNTIME to a bundled runtime with @oai/artifact-tool." >&2
  exit 1
fi
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
ln -s "$runtime/node/node_modules" "$temp/node_modules"
cp evaluation/workbook81/build.mjs "$temp/"
out=$1
shift
if [[ $# -gt 0 ]]; then shift; fi
"$runtime/node/bin/node" "$temp/build.mjs" "$out" "$@"
"$runtime/python/bin/python3" evaluation/workbook81/verify.py "$out" "$@"
for file in "$out"/{benchmark,participant}.xlsx.inspect.ndjson; do
  if [[ -f "$file" ]]; then mv "$file" "$out/.xlsx/"; fi
done
