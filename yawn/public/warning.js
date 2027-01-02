(() => {
  const root = document.getElementById('warning');
  const all = selector => root.querySelectorAll(selector);
  function choose(control, panel, value) {
    for (const button of all('[data-' + control + ']')) {
      button.setAttribute('aria-pressed', String(button.dataset[control] === value));
    }
    for (const view of all('[data-' + panel + ']')) view.hidden = view.dataset[panel] !== value;
  }
  function show(stage) {
    for (const detail of all('details[open]')) detail.open = false;
    choose('stage', 'snapshot', stage);
    for (const note of all('[data-basis]')) note.hidden = note.dataset.basis !== stage;
    choose('delay', 'impact', null);
  }
  for (const button of all('[data-stage]')) {
    button.addEventListener('click', () => show(button.dataset.stage));
  }
  for (const button of all('[data-delay]')) {
    button.addEventListener('click', () => choose('delay', 'impact', button.dataset.delay));
  }
  document.addEventListener('review-reset', () => show('1'));
  show(location.hash === '#warning-split' ? 'split' : '1');
  addEventListener('hashchange', () => { if (location.hash === '#warning-split') show('split'); });
  root.querySelector('#watch-dates').hidden = false;
  root.querySelector('.watch-options').hidden = false;
})();

(() => {
  const options = document.getElementById('batch-options');
  function select(value) {
    for (const button of options.querySelectorAll('button'))
      button.setAttribute('aria-pressed', String(button.dataset.repeat === value));
    for (const view of document.querySelectorAll('#batch [data-job]'))
      view.hidden = view.dataset.job !== value;
  }
  for (const button of options.querySelectorAll('button'))
    button.addEventListener('click', () => select(button.dataset.repeat));
  document.addEventListener('review-reset', () => select('0'));
  select('0');
  options.hidden = false;
})();
