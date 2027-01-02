// Never ask for a video while the visitor is exploring the glass.
const video = document.querySelector('#film video');
const play = document.querySelector('#play');
const replay = document.querySelector('#replay');
const notice = document.querySelector('#notice');
const time = document.querySelector('#film time');
const seek = document.querySelector('#seek');
const narrow = matchMedia('(max-width: 640px) and (orientation: portrait)');
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
let visible = false;
let intent = null; // null follows the OS. Explicit Play or Pause survives scrolling.
let request = 0;
let resumeAt = null;
let loadingCut = null;
let clipURL;
const retries = new Map();
const wantsPlay = () => visible && !document.hidden && (intent ?? !reduce.matches);
const playing = () => !video.paused || (loadingCut && wantsPlay());

const rail = document.querySelector('.transport');
let idle;
function showControls() {
  clearTimeout(idle);
  rail.classList.remove('quiet');
  if (!video.paused) {
    idle = setTimeout(() => rail.classList.add('quiet'), 1800);
  }
}
function reflectPlayback() {
  play.title = !playing() || video.error ? 'Play' : 'Pause';
  play.setAttribute('aria-label', play.title);
  if (video.paused) showControls();
  else if (intent === null) rail.classList.add('quiet');
  else showControls();
}
// The toggle is always available. Pausing keeps seek and replay on screen.
rail.addEventListener('focusin', showControls);
rail.addEventListener('pointerdown', showControls);
document.querySelector('#film').addEventListener('pointermove', event => {
  if (event.pointerType !== 'touch') showControls();
});

function source() {
  return narrow.matches ? '/mobile' : '/desktop';
}

function pause() {
  request++;
  video.pause();
  if (loadingCut) reflectPlayback();
}

function selectCut() {
  const format = video.canPlayType('video/mp4; codecs="avc1.640028"') ? '.mp4' : '.webm';
  seek.disabled = true;
  const path = source() + format;
  if (!video.hasAttribute('data-whole-clip')) {
    video.src = path;
    return;
  }
  if (loadingCut?.path === path) return;
  // Static Pages may return the entire movie for every byte-range request.
  // Decode only the selected clip and let the browser seek in its local Blob.
  releaseClip();
  const job = loadingCut = {path};
  reflectPlayback();
  showLoading();
  loadClip(job, format);
}

function releaseClip() {
  loadingCut = null;
  if (!clipURL) return;
  video.removeAttribute('src');
  video.load();
  URL.revokeObjectURL(clipURL);
  clipURL = null;
}
addEventListener('pagehide', event => {
  if (!event.persisted) releaseClip();
});

async function loadClip(job, format) {
  const retry = retries.get(job.path) || 0;
  try {
    // A failed module import can remain cached. Change the local fragment on retry.
    const clip = await import(job.path + '.js' + (retry ? '#' + retry : ''));
    if (job !== loadingCut) return; // rotation or navigation superseded the load
    const data = atob(clip.default);
    const bytes = new Uint8Array(data.length);
    for (let i=0; i<data.length; ++i) bytes[i] = data.charCodeAt(i);
    clipURL = URL.createObjectURL(new Blob([bytes], {type:'video/' + format.slice(1)}));
    video.src = clipURL;
  } catch {
    if (job !== loadingCut) return;
    retries.set(job.path, retry + 1);
    loadingCut = null;
    failed();
    return;
  }
  loadingCut = null;
  clearLoading();
  sync();
}

// A short network delay should not flash a status beneath the controls.
let waiting;
const loading = 'Loading film…';
function clearLoading() {
  clearTimeout(waiting);
  if (notice.textContent === loading) notice.textContent = '';
}
function showLoading() {
  clearLoading();
  waiting = setTimeout(() => {
    if ((loadingCut || !video.paused) && !video.error && !notice.textContent) notice.textContent = loading;
  }, 1500);
}
video.addEventListener('waiting', showLoading);
video.addEventListener('playing', clearLoading);
video.addEventListener('pause', clearLoading);

function failed() {
  clearLoading();
  if (video.error) seek.disabled = true;
  intent = false;
  reflectPlayback();
  notice.textContent = 'Film unavailable. Try again or open the transcript.';
}

async function start() {
  const id = ++request;
  notice.textContent = '';
  if (!video.src || video.error) selectCut();
  if (loadingCut) return;
  try {
    await video.play();
  } catch {
    if (id !== request) return;
    failed();
    if (!video.error) notice.textContent = 'Select Play to start the film.';
  }
}

function sync() {
  if (!wantsPlay()) pause();
  else if (loadingCut) reflectPlayback();
  else if (video.paused) start();
}

video.addEventListener('error', failed);
video.addEventListener('loadedmetadata', () => {
  if (resumeAt !== null) video.currentTime = resumeAt;
  resumeAt = null;
  seek.disabled = false;
});
video.poster = source() + '.webp';
narrow.addEventListener('change', () => {
  video.poster = source() + '.webp';
  if (!video.src && !loadingCut) return;
  resumeAt = resumeAt ?? video.currentTime;
  pause();
  // Restore the same evidence even if the user rotated while paused.
  video.preload = 'metadata';
  selectCut();
  sync();
});
reduce.addEventListener('change', () => {
  if (reduce.matches && intent === true) intent = null;
  sync();
});

function watch() {
  intent = true;
  if (!visible) video.scrollIntoView({block:'center'});
  sync();
}

function togglePlayback() {
  if (!playing() || video.error) watch();
  else {
    intent = false;
    pause();
  }
}
play.addEventListener('click', togglePlayback);
video.addEventListener('click', togglePlayback);
replay.addEventListener('click', () => {
  resumeAt = null;
  if (video.src && !video.error) video.currentTime = 0;
  watch();
});

video.addEventListener('play', reflectPlayback);
video.addEventListener('pause', reflectPlayback);
function position(seconds) {
  time.textContent = '0:' + String(Math.floor(seconds)).padStart(2, '0');
  seek.style.setProperty('--played', (100 * Math.min(seconds / seek.max, 1)) + '%');
  const whole = Math.floor(seconds);
  seek.setAttribute('aria-valuetext', whole + (whole === 1 ? ' second' : ' seconds') + ' of 58');
}
seek.addEventListener('input', () => {
  video.currentTime = seek.valueAsNumber;
  position(seek.valueAsNumber);
});
video.addEventListener('timeupdate', () => {
  if (seek.matches(':active') || resumeAt !== null) return;
  // End lands on the last complete second, before the seamless return.
  seek.value = Math.floor(video.currentTime);
  position(video.currentTime);
});
// The transcript doubles as an index. A jump never overrides a manual pause
// or motion preference. Load on demand, including before the first Play.
const chapters = document.querySelector('#chapters');
chapters.hidden = false;
chapters.addEventListener('click', event => {
  const chapter = event.target.closest('[data-second]');
  if (!chapter) return;
  intent = false;
  pause();
  notice.textContent = '';
  const second = Number(chapter.dataset.second);
  if (!video.src || video.error || !video.readyState) {
    resumeAt = second;
    video.preload = 'auto';
    if (!video.src || video.error) selectCut();
  } else {
    resumeAt = null;
    video.currentTime = second;
  }
  seek.value = second;
  position(second);
  play.focus({preventScroll:true});
  video.scrollIntoView({block:'center'});
});
rail.hidden = false;
document.addEventListener('visibilitychange', sync);

// Both the picture and its bottom caption must fit. Allow rounding at the edges.
new IntersectionObserver(entries => {
  const entry = entries[entries.length-1];
  visible = entry.intersectionRatio >= .995;
  sync();
}, {threshold: .995}).observe(video);
