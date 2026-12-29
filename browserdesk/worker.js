// Runs in its own disposable, memory-backed environment. No user text is executed.
const root = 'https://embedded.invalid/';
async function inflate(text) {
  const data = atob(text);
  const compressed = new Uint8Array(data.length);
  for (let i=0; i<data.length; i++) compressed[i] = data.charCodeAt(i);
  const stream = new Response(compressed).body.pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).arrayBuffer();
}
async function boot(assets) {
  const loaded = {};
  for (const name of Object.keys(assets)) {
    loaded[name] = await inflate(assets[name]);
    delete assets[name];
  }
  // Serve only the two embedded binaries expected by the loader. No network fallback.
  self.fetch = async url => {
    url = String(url);
    const type = url === root+'pyodide.asm.wasm' ? 'application/wasm'
      : url === root+'python_stdlib.zip' ? 'application/zip' : null;
    if (!type) throw new Error('Unavailable dependency');
    const bytes = loaded[url.slice(root.length)];
    delete loaded[url.slice(root.length)];
    return new Response(bytes, {headers:{'Content-Type':type}});
  };
  const py = await loadPyodide({
    indexURL:root, packageBaseUrl:root, createPyodideModule:_createPyodideModule,
    lockFileContents:new TextDecoder().decode(loaded['pyodide-lock.json']),
    stdout:()=>{}, stderr:()=>{}
  });
  py.unpackArchive(loaded['engine.zip'], 'zip');
  return py.runPython(`
import json
from browserdesk.engine import dispatch
def run(value):
    return json.dumps(dispatch(json.loads(value)), allow_nan=False)
run
`);
}

let calculate;
self.onmessage = async ({data}) => {
  try {
    if (!calculate) {
      calculate = await boot(data);
      postMessage({ready:true});
    } else {
      postMessage(JSON.parse(calculate(JSON.stringify(data))));
    }
  } catch (error) {
    postMessage({failed:true});
  }
};
