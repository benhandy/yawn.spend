(() => {
  const text = document.getElementById('copy');
  const buttons = document.getElementById('prepare');
  const extra = document.getElementById('include-plans');
  function prepare() {
    const pair = document.querySelector('.pair:not([hidden])');
    const plan = document.getElementById('forecast').dataset.brief;
    const tasks = document.getElementById('experiment').dataset.brief;
    if (!plan || !tasks || !pair) return;
    const include = extra.getAttribute('aria-pressed') === 'true';
    document.getElementById('brief-map').textContent = pair.querySelector('.story').dataset.key;
    const sections = [pair.dataset.brief.trim()];
    if (include) sections.push('Separate scenarios · Excluded from the bill. Do not add these estimates together.', plan, tasks);
    const lines = sections.join('\n\n').split('\n');
    const output = document.createDocumentFragment();
    for (const [index, line] of lines.entries()) {
      if (index) output.append('\n');
      if (/^(Net change|Aster Studio|Separate |A0[123] · Provider [123]   )/.test(line)) {
        const heading = document.createElement('b');
        heading.textContent = line;
        output.append(heading);
      } else output.append(line);
    }
    text.replaceChildren(output);
    const selection = document.getElementById('selection');
    const bill = document.createElement('strong');
    bill.textContent = document.querySelector('#choices [aria-pressed=true]').textContent + ' · ' +
      pair.querySelector('h2').textContent;
    const separate = document.createElement('p');
    separate.className = 'note';
    separate.textContent = !include ? 'Bill comparison only.' : 'Separate scenarios in this brief · Credit overage estimate ' +
      document.getElementById('pace-cost').textContent + ' · Agent plan ' +
      document.getElementById('count').textContent + ' tasks/day. Neither changes the bill.';
    selection.replaceChildren(bill, separate);
    buttons.hidden = false;
  }
  extra.addEventListener('click', () => {
    extra.setAttribute('aria-pressed', String(extra.getAttribute('aria-pressed') !== 'true'));
    prepare();
  });
  document.addEventListener('review-reset', () => extra.setAttribute('aria-pressed','false'));
  document.addEventListener('review-change', prepare);
  document.getElementById('save').addEventListener('click', () => {
    prepare();
    const a = document.createElement('a');
    a.download = 'aster-' + document.querySelector('.pair:not([hidden])').dataset.pair + '.txt';
    a.href = URL.createObjectURL(new Blob([text.textContent], {type:'text/plain;charset=utf-8'}));
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  });
  document.getElementById('print').addEventListener('click', () => window.print());
  const preview = text.closest('details');
  let wasOpen;
  window.addEventListener('beforeprint', () => {
    wasOpen = preview.open;
    preview.open = true;
  });
  window.addEventListener('afterprint', () => { preview.open = wasOpen; });
  prepare();
})();
