// Display the same fixed projections as the workspace. Never price in JavaScript.
const panel = document.querySelector('#experiment');
const byId = id => document.getElementById(id);
const volume = byId('volume');
const projections = JSON.parse(panel.dataset.projections);
function update() {
  const item = projections[volume.value];
  byId('count').textContent = item.tasks_day;
  byId('growth').textContent = item.growth === '0%' ? 'Current pace' : item.growth;
  volume.setAttribute('aria-valuetext', item.tasks_day + ' tasks per day');
  byId('demand').textContent = item.tasks + ' tasks planned' +
    (item.outside === '0' ? '' : ' · ' + item.outside + ' beyond capacity');
  for (const button of panel.querySelectorAll('[data-pace]')) {
    button.setAttribute('aria-pressed', String(button.dataset.pace === volume.value));
  }
  byId('balance').textContent = item.balance + ' credits ' + item.direction + ' at month end';
  const excess = item.direction === 'over';
  const cost = document.createElement('strong');
  cost.textContent = '$' + item.cost.replace(/\.00$/, '');
  byId('estimate').replaceChildren(...(excess
    ? [cost, ' estimated overage · First over on ' + item.first_over]
    : ['Room for ' + item.reserve + ' more similar tasks']));
  const demand = item.demand + ' credits projected over 12 days.';
  byId('working').textContent = demand;
  panel.dataset.brief = [
    'Separate agent plan · Inbox triage · 1–30 April 2026 · USD',
    'T-04 through 18 April · 648,000 of 1,200,000 used. 552,000 credits left.',
    item.tasks_day + ' tasks per day · ' + byId('demand').textContent + '.',
    demand + ' At 60 credits per task, 9,200 similar tasks fit.',
    byId('balance').textContent + '. ' + byId('estimate').textContent + '.',
    'S-04 assumes a dedicated pool and permitted overage at $0.025 per credit.'
  ].join('\n');
  document.dispatchEvent(new Event('review-change'));
}
volume.addEventListener('input', update);
for (const button of panel.querySelectorAll('[data-pace]')) {
  button.addEventListener('click', () => {
    volume.value = button.dataset.pace;
    update();
  });
}
document.addEventListener('review-reset', () => {
  volume.value = volume.defaultValue;
  update();
});
window.addEventListener('pageshow', update);
update();
panel.hidden = false;
