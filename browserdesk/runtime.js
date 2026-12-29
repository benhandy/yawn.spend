// The only persistent state is bundled application code. A worker is created on demand.
let worker, timer, sequence = 0, ready = false;
let runtime = document.getElementById('assets').textContent;
// Keep only immutable compressed code blobs after first use. Worker startup
// can share those bytes without cloning a multi-megabyte base64 string.
function binaries() {
  if (typeof runtime==='string') {
    const assets = JSON.parse(runtime);
    for (const key of Object.keys(assets)) assets[key] = new Blob([decodeBytes(assets[key])]);
    runtime = assets;
  }
  return runtime;
}
document.getElementById('assets').remove();

// Terminating WebAssembly during compilation can crash Firefox. Before the
// ready event only embedded code has been sent. Remove every job callback,
// retire on readiness, and allow only one such code-only worker at a time.
let warming, retirement, idle;
// The review lives in the UI. A quiescent Python heap is disposable.
function releaseIdle(instance) {
  if (worker===instance && ready && !timer) discardWorker();
}
function scheduleRelease() {
  clearTimeout(idle);
  if (worker && ready) idle = setTimeout(releaseIdle,60000,worker);
}
function retireBoot(instance) {
  warming = instance;
  const finish = () => {
    if (warming!==instance) return;
    clearTimeout(retirement);
    warming = null;
    instance.terminate();
  };
  instance.onmessage = instance.onerror = instance.onmessageerror = finish;
  retirement = setTimeout(finish,30000);
}

function discardWorker() {
  ++sequence;
  clearTimeout(idle);
  clearTimeout(timer);
  timer = null;
  if (worker) {
    if (ready) worker.terminate();
    else retireBoot(worker);
  }
  worker = null;
  ready = false;
}
async function openWorker(id) {
  const {worker:code, ...assets} = binaries();
  const stream = code.stream().pipeThrough(new DecompressionStream('gzip'));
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
  clearTimeout(idle);
  const id = ++sequence;
  const fail = () => {
    if (sequence !== id) return;
    if (worker) ready = true; // failed or timed-out boot cannot be reused
    discardWorker();
    problem('Could not finish on this device. Try again in a current browser with WebAssembly enabled.');
  };
  timer = setTimeout(fail, 30000);
  busy(ready ? 'Checking evidence…' : 'Starting the on-device engine…');
  try {
    const message = await job();
    if (id !== sequence) return;
    if (warming) {
      clearTimeout(retirement);
      worker = warming;
      warming = null;
    }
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
      scheduleRelease();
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
    if (error instanceof InputError) {
      scheduleRelease();
      problem(error.message);
    }
    else fail();
  }
}
