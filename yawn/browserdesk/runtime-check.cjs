// Read the linked runtime itself. npm metadata cannot establish native versions.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {loadPyodide} = require('pyodide');

(async()=>{
  const inventory=JSON.parse(fs.readFileSync(process.argv[2] ||
    'reports/analyzer-release/inventory.json','utf8'));
  const runtime=await loadPyodide();
  const linked=JSON.parse(runtime.runPython(`
import json, sys, pyexpat, zlib, struct
json.dumps({
    'python': sys.version.split()[0],
    'emscripten': '.'.join(map(str, sys._emscripten_info.emscripten_version)),
    'expat': pyexpat.EXPAT_VERSION.removeprefix('expat_'),
    'zlib': zlib.ZLIB_RUNTIME_VERSION,
    'bits': struct.calcsize('P') * 8,
})
`));
  const components=['Pyodide '+runtime.version, 'CPython '+linked.python,
    'Emscripten '+linked.emscripten, 'Expat '+linked.expat, 'zlib '+linked.zlib];
  assert.equal(linked.bits,32);
  assert.deepEqual(components,inventory.shipped.slice(0,5));
  assert.deepEqual(inventory.billingFormats,['csv','tsv','json','xlsx','csv.gz','tsv.gz','json.gz']);
  console.log(components.join(', '), '· wasm32 · distribution inventory matches');
})().catch(e=>{console.error(e.message);process.exitCode=1});
