// Runs in its own disposable, memory-backed environment. No user text is executed.
const root = 'https://embedded.invalid/';
async function boot(assets) {
  // Inflate each pinned asset once, only as the runtime needs it. Stream Wasm
  // directly into the browser loader instead of buffering a second module.
  function consume(name) {
    if (!Object.hasOwn(assets,name)) throw new Error('Unavailable dependency');
    const bytes = decodeBytes(assets[name]);
    delete assets[name];
    return new Response(bytes).body.pipeThrough(new DecompressionStream('gzip'));
  }
  // Serve only the two embedded binaries expected by the loader. No network fallback.
  self.fetch = async url => {
    url = String(url);
    const type = url === root+'pyodide.asm.wasm' ? 'application/wasm'
      : url === root+'python_stdlib.zip' ? 'application/zip' : null;
    if (!type) throw new Error('Unavailable dependency');
    return new Response(consume(url.slice(root.length)), {headers:{'Content-Type':type}});
  };
  const py = await loadPyodide({
    indexURL:root, packageBaseUrl:root, createPyodideModule:_createPyodideModule,
    lockFileContents:await new Response(consume('pyodide-lock.json')).text(),
    stdout:()=>{}, stderr:()=>{}
  });
  py.unpackArchive(await new Response(consume('engine.zip')).arrayBuffer(), 'zip');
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
