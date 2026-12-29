// The only persistent state is bundled application code. A worker is created on demand.
let worker, timer, sequence = 0, ready = false;
const runtime = document.getElementById('assets').textContent;
document.getElementById('assets').remove();

function discardWorker() {
  ++sequence;
  clearTimeout(timer);
  timer = null;
  worker?.terminate();
  worker = null;
  ready = false;
}
async function openWorker(id) {
  const assets = JSON.parse(runtime);
  const compressed = decodeBytes(assets.worker);
  delete assets.worker;
  const stream = new Response(compressed).body.pipeThrough(new DecompressionStream('gzip'));
  const source = new Blob([await new Response(stream).arrayBuffer()], {type:'text/javascript'});
  if (sequence !== id) return;
  const url = URL.createObjectURL(source);
  try {
    worker = new Worker(url);
    worker.postMessage(assets);
  } finally {
    URL.revokeObjectURL(url);
  }
}
async function request(job, accept) {
  // Never reassign a worker awaiting an earlier reply to a new request.
  if (timer || (worker && !ready)) discardWorker();
  const id = ++sequence;
  const fail = () => {
    if (sequence !== id) return;
    discardWorker();
    problem('Could not finish on this device. Try again in a current browser with WebAssembly enabled.');
  };
  timer = setTimeout(fail, 30000);
  busy(ready ? 'Checking evidence…' : 'Starting the on-device engine…');
  try {
    const message = await job();
    if (id !== sequence) return;
    if (!worker) await openWorker(id);
    if (id !== sequence) return;
    const send = () => worker.postMessage(message);
    worker.onerror = worker.onmessageerror = fail;
    worker.onmessage = ({data}) => {
      if (sequence !== id) return;
      if (data.ready) {
        ready = true;
        busy('Checking evidence…');
        send();
        return;
      }
      clearTimeout(timer);
      timer = null;
      // Release the message closure even for holds and dismissed comparisons.
      worker.onmessage = worker.onerror = worker.onmessageerror = null;
      if (data.failed) return fail();
      if (!data.ok) return problem(data.error);
      busy('');
      accept(data, message);
    };
    if (ready) send();
  } catch (error) {
    if (sequence !== id) return;
    clearTimeout(timer);
    timer = null;
    if (error instanceof InputError) problem(error.message);
    else fail();
  }
}
