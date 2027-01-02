function setupReview() {
  // A native form accepts one source. Enable the multipart picker only when
  // this document can package every selected file into a single envelope.
  const delivery = document.querySelector('#upload input[type=file]');
  if (delivery && window.fetch && window.DataTransfer) delivery.multiple = true;
  const root = document.querySelector('.journal');
  if (!root || root.dataset.ready) return;
  root.dataset.ready = '1';
  const deck = root.querySelector('.chapters'), pages = [...deck.querySelectorAll('.spread')];
  const steps = [...deck.querySelectorAll('.steps button')];
  const last = pages.length-1, prev = deck.querySelector('#prev'), next = deck.querySelector('#next');
  let current = 0;
  const overview = root.querySelector('#overview');
  const summary = () => {
    overview.open = true;
    overview.querySelector('summary').focus();
    overview.scrollIntoView({block:'start'});
  };
  function show(i, remember=true) {
    current = Math.max(0, Math.min(last, i));
    pages.forEach((page,index) => {
      page.hidden = index !== current;
      steps[index].setAttribute('aria-current', String(index === current));
    });
    if (remember) history.replaceState(history.state, '', '#'+pages[current].id);
    deck.querySelector('#position').textContent = (current+1)+' / '+pages.length;
    deck.querySelector('#inspect').href = pages[current].querySelector('a').href;
    prev.disabled = current === 0;
    next.textContent = current === last ? 'Summary ↓' : 'Next →';
  }
  deck.querySelector('.turn').hidden = deck.querySelector('.steps').hidden = false;
  steps.forEach((button,i) => button.onclick = () => show(i));
  prev.onclick = () => show(current-1);
  next.onclick = () => current === last ? summary() : show(current+1);
  deck.onkeydown = e => {
    if (e.altKey || e.metaKey || e.ctrlKey || !['ArrowLeft','ArrowRight'].includes(e.key)) return;
    e.preventDefault();
    show(current+(e.key === 'ArrowRight' ? 1 : -1));
    if (document.activeElement === document.body) deck.focus();
  };
  let touch;
  deck.ontouchstart = e => { touch = e.touches.length === 1 ? e.touches[0] : null; };
  deck.ontouchend = e => {
    if (!touch || e.touches.length) return;
    const end = e.changedTouches[0], dx = touch.clientX - end.clientX;
    if (Math.abs(dx) > Math.max(50, Math.abs(end.clientY-touch.clientY)*2)) show(current+Math.sign(dx));
    touch = null;
  };
  function restoreView() {
    if (!root.isConnected) return;
    const i = pages.findIndex(page => '#'+page.id === location.hash);
    if (i >= 0) show(i, false);
    const target = document.getElementById(location.hash.slice(1));
    if (target && target.closest('details')) target.closest('details').open = true;
  }
  show(0, false);
  restoreView();
  window.addEventListener('hashchange', restoreView);
  let folded;
  window.addEventListener('beforeprint', () => {
    folded = [...root.querySelectorAll('.fold:not([open])')];
    folded.forEach(el => el.open = true);
  });
  window.addEventListener('afterprint', () => folded?.forEach(el => el.open = false));
  root.querySelectorAll('[data-open]').forEach(link => link.onclick = () => {
    document.querySelector(link.hash).closest('details').open = true;
  });
  const modal = root.querySelector('dialog'), drawer = modal.querySelector('#drawer');
  if (!modal.showModal || !window.fetch) return;
  const copy = root.querySelector('#copy-month');
  if (copy && navigator.clipboard) {
    copy.hidden = false;
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(new URL(copy.dataset.path,location.href).href);
        copy.textContent = 'Link copied · membership required';
      } catch {
        copy.textContent = 'Select the review link below';
        root.querySelector('#manual-link').hidden = false;
      }
    };
  }
  let job, opener;
  modal.querySelector('button').onclick = () => modal.close();
  window.addEventListener('popstate', () => {
    if (modal.open) modal.close();
    // History traversal can refocus a fragment after the dialog has closed.
    if (opener && !history.state?.evidence) {
      const target = opener;
      requestAnimationFrame(() => { if (!modal.open) target.focus({preventScroll:true}); });
      opener = null;
    }
  });
  modal.onclose = () => {
    if (job) job.abort();
    drawer.replaceChildren();
    opener?.focus({preventScroll:true});
    if (history.state?.evidence) history.back();
  };
  root.addEventListener('click',async e => {
    const link = e.target.closest('a[data-proof]');
    if (!link || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    if (job) job.abort();
    const request = job = new AbortController();
    if (!modal.open) {
      opener = link;
      history.pushState({evidence:true},'');
      modal.showModal();
    }
    drawer.textContent = 'Opening evidence…';
    try {
      const res = await fetch(link.href, {signal:request.signal});
      const proof = new DOMParser().parseFromString(await res.text(),'text/html').querySelector('#proof');
      if (!res.ok || !proof) throw Error();
      if (request.signal.aborted) return;
      drawer.replaceChildren(proof);
    } catch {
      if (request.signal.aborted) return;
      drawer.textContent = 'Evidence unavailable. Refresh the review and check your access.';
    }
    drawer.focus({preventScroll:true});
    modal.scrollTop = 0;
  });
}
setupReview();

document.addEventListener('click', async event => {
  const button = event.target.closest('[data-sample]');
  if (!button) return;
  const form = document.querySelector('#upload'), input = form.elements.source;
  const samples = document.querySelectorAll('[data-sample]');
  if (input.disabled) return;
  samples.forEach(b => b.disabled = true);
  input.disabled = true;
  try {
    const res = await fetch('/demo/invoice/'+button.dataset.sample);
    if (!res.ok || res.redirected) throw Error();
    const selection = new DataTransfer();
    selection.items.add(new File([await res.blob()],'delivery.bin'));
    input.files = selection.files;
    document.querySelector('#selection').replaceChildren();
    input.disabled = false;
    form.requestSubmit(form.querySelector('[value=preview]'));
  } catch {
    input.disabled = false;
    document.querySelector('#progress').textContent = 'Sample unavailable. Refresh and retry.';
  } finally {
    samples.forEach(b => b.disabled = false);
  }
});
