// A single local source is selected only when the film comes into view.
const video = document.querySelector('#film video');
const play = document.querySelector('#play');
const replay = document.querySelector('#replay');
const notice = document.querySelector('#notice');
const time = document.querySelector('#film time');
const progress = document.querySelector('#film progress');
const narrow = matchMedia('(max-width: 640px) and (orientation: portrait)');
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
let visible = false;
let automatic = !reduce.matches;
let request = 0;

function source() {
  return narrow.matches ? '/mobile' : '/desktop';
}

function pause() {
  request++;
  video.pause();
}

function selectCut() {
  const format = video.canPlayType('video/mp4; codecs="avc1.640028"') ? '.mp4' : '.webm';
  video.src = source() + format;
}

async function start() {
  const id = ++request;
  notice.textContent = '';
  if (!video.src || video.error) selectCut();
  try {
    await video.play();
  } catch {
    if (id !== request) return;
    automatic = false;
    play.textContent = 'Play';
    notice.textContent = video.error ? 'Film unavailable. Try again or read the walkthrough.' : 'Select Play to start the film.';
  }
}

function sync() {
  if (!visible || document.hidden) pause();
  else if (automatic) start();
}

video.addEventListener('error', () => {
  automatic = false;
  play.textContent = 'Play';
  notice.textContent = 'Film unavailable. Try again or read the walkthrough.';
});

function setPoster() {
  video.poster = source() + '.webp';
}

let resumeAt = null;
video.addEventListener('loadedmetadata', () => {
  if (resumeAt !== null) video.currentTime = resumeAt;
  resumeAt = null;
});

setPoster();
narrow.addEventListener('change', () => {
  setPoster();
  if (!video.src) return;
  resumeAt = resumeAt ?? video.currentTime;
  pause();
  // Load metadata even when paused so rotation restores the evidence frame.
  video.preload = 'metadata';
  selectCut();
  sync();
});
reduce.addEventListener('change', () => {
  automatic = !reduce.matches;
  if (!automatic) pause();
  else sync();
});
play.addEventListener('click', () => {
  automatic = video.paused || Boolean(video.error);
  if (automatic) start();
  else pause();
});
replay.addEventListener('click', () => {
  automatic = true;
  resumeAt = null;
  if (video.src && !video.error) video.currentTime = 0;
  start();
});
video.addEventListener('play', () => { play.textContent = 'Pause'; });
video.addEventListener('pause', () => { play.textContent = 'Play'; });
video.addEventListener('timeupdate', () => {
  progress.value = video.currentTime;
  time.textContent = '0:' + String(Math.floor(video.currentTime)).padStart(2, '0');
});
document.querySelector('.transport').hidden = false;
document.addEventListener('visibilitychange', sync);
new IntersectionObserver(([entry]) => {
  visible = entry.intersectionRatio >= .55;
  sync();
}, {threshold: [0, .55]}).observe(video);
