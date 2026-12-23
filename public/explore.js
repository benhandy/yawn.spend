// The fragment names the selected comparison. Other anchors keep it in history.
(() => {
  const root = document.querySelector('.review');
  const options = root.querySelectorAll('[data-show]');
  const pairs = [...root.querySelectorAll('.pair')];
  const select = id => {
    const active = pairs.find(pair => pair.dataset.pair === id) || pairs[0];
    for (const pair of pairs) pair.hidden = pair !== active;
    for (const button of options) {
      button.setAttribute('aria-pressed', String(button.dataset.show === active.dataset.pair));
    }
    document.getElementById('position').textContent = active.dataset.position;
    document.dispatchEvent(new Event('review-change'));
  };
  function restore() {
    select(location.hash.match(/^#bills-(12|13|23)$/)?.[1] || history.state?.pair);
  }
  for (const button of options) button.addEventListener('click', () => {
    const pair = button.dataset.show;
    if (button.getAttribute('aria-pressed') === 'true') return;
    history.pushState({pair}, '', '#bills-' + pair);
    select(pair);
  });
  root.querySelectorAll('a[href^="#"]').forEach(link => link.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const pair = root.querySelector('.pair:not([hidden])').dataset.pair;
    history.pushState({pair}, '', link.hash);
    const target = document.querySelector(link.hash);
    target.tabIndex = -1;
    target.focus({preventScroll:true});
    target.scrollIntoView();
  }));
  window.addEventListener('popstate', restore);
  restore();
  document.getElementById('restart').addEventListener('click', () => {
    history.replaceState(null, '', '#overview');
    for (const item of root.querySelectorAll('details')) item.open = false;
    document.dispatchEvent(new Event('review-reset'));
    select('12');
    document.getElementById('overview').focus();
    root.scrollIntoView();
  });
  document.getElementById('choices').hidden = false;
  document.getElementById('restart').hidden = false;
})();
