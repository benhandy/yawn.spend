// The comparison belongs to history. Prices and workloads stay in this page only.
(() => {
  const root = document.querySelector('.review');
  const options = root.querySelectorAll('[data-show]');
  const pairs = [...root.querySelectorAll('.pair')];
  const chapters = [...root.querySelectorAll('.tools a')];
  const select = id => {
    const active = pairs.find(pair => pair.dataset.pair === id) || pairs[0];
    for (const pair of pairs) pair.hidden = pair !== active;
    for (const button of options) {
      button.setAttribute('aria-pressed', String(button.dataset.show === active.dataset.pair));
    }
    document.getElementById('position').textContent = active.dataset.position;
    document.dispatchEvent(new Event('review-change'));
  };
  function showChapter(hash) {
    for (const link of chapters) {
      const section = document.getElementById(link.hash.slice(1));
      section.hidden = hash !== link.hash;
      link.setAttribute('aria-expanded', String(!section.hidden));
      link.setAttribute('aria-controls', section.id);
    }
  }
  function reveal(target) {
    const evidence = target.closest('details');
    if (evidence) {
      evidence.open = true;
      target = evidence.querySelector('summary');
    } else target.tabIndex = -1;
    target.focus({preventScroll:true});
    target.scrollIntoView({block:'start'});
  }
  function restore() {
    const hash = location.hash;
    const deepLink = hash.match(/^#(bills|south)-(12|13|23)$/);
    select(deepLink?.[2] || history.state?.pair);
    showChapter(hash);
    if (deepLink?.[1] === 'bills') return;
    const target = document.getElementById(hash.slice(1));
    if (target && root.contains(target) && (deepLink || target.getClientRects().length)) reveal(target);
  }
  for (const button of options) button.addEventListener('click', () => {
    const pair = button.dataset.show;
    if (button.getAttribute('aria-pressed') === 'true') return;
    history.pushState({pair}, '', '#bills-' + pair);
    select(pair);
    showChapter('');
  });
  root.querySelectorAll('a[href^="#"]').forEach(link => link.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const pair = root.querySelector('.pair:not([hidden])').dataset.pair;
    const hash = link.getAttribute('aria-expanded') === 'true' ? '#plans' : link.hash;
    history.pushState({pair}, '', hash);
    restore();
  }));
  window.addEventListener('popstate', restore);
  restore();
  document.getElementById('restart').addEventListener('click', () => {
    history.replaceState(null, '', '#overview');
    for (const item of root.querySelectorAll('details')) item.open = false;
    document.dispatchEvent(new Event('review-reset'));
    restore();
    root.scrollIntoView();
  });
  document.getElementById('choices').hidden = false;
  document.getElementById('restart').hidden = false;
})();
