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
  byId('balance').textContent = item.balance + ' credits ' + item.direction + ' at month end';
  const excess = item.direction === 'over';
  const cost = document.createElement('strong');
  cost.textContent = '$' + item.cost.replace(/\.00$/, '');
  byId('estimate').replaceChildren(...(excess
    ? ['First over on ' + item.first_over + ' · ', cost, ' estimated overage']
    : ['Within allowance · No projected overage']));
  byId('working').textContent = item.tasks_day + ' × 12 days × 60 credits = ' +
    item.demand + ' credits needed. ' + (excess
      ? item.balance + ' above the 552,000 left today.'
      : 'You have 552,000 left today.');
}
volume.addEventListener('input', update);
for (const button of panel.querySelectorAll('[data-pace]')) {
  button.addEventListener('click', () => {
    volume.value = button.dataset.pace;
    update();
  });
}
window.addEventListener('pageshow', update);
update();
panel.hidden = false;
