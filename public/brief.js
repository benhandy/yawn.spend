(() => {
  const text = document.getElementById('copy');
  const buttons = document.getElementById('prepare');
  function prepare() {
    const pair = document.querySelector('.pair:not([hidden])');
    const plan = document.getElementById('forecast').dataset.brief;
    const tasks = document.getElementById('experiment').dataset.brief;
    if (!plan || !tasks || !pair) return;
    text.textContent = [pair.dataset.brief.trim(), plan, tasks].join('\n\n');
    document.getElementById('selection').textContent = [
      pair.querySelector('h2').textContent, 'Credit plan · ' + document.getElementById('pace-cost').textContent,
      'Agent plan · ' + document.getElementById('count').textContent + ' tasks/day'
    ].join('  /  ');
    buttons.hidden = false;
  }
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
