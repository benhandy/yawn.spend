(() => {
  const root = document.getElementById('forecast');
  if (!root) return;
  const cases = JSON.parse(root.dataset.cases);
  const part = name => root.querySelector('#pace-' + name);
  const target = part('target');
  const wait = part('wait');

  function update(announce = true) {
    const model = cases[target.value + '-' + wait.value];
    const date = model.start + ' April';
    const crossing = model.over ? 'First over on ' + model.over + ' April.' : 'Within allowance.';
    const result = model.finish + ' credits by 30 April. ' + crossing;
    const delay = model.extra === '0.00' ? '' :
      '$' + model.extra + ' more than starting on 15 April.';
    let action;
    if (model.feasible) {
      action = 'To stay within plan, use up to ' + model.safe + ' credits a day from ' + date + '.';
    } else if (model.safe) {
      action = 'Only ' + model.safe + ' credits a day fit. Switch to the assumed minimum of 360 by 19 April.';
    } else {
      action = 'This starts too late. Reduce to 360 credits a day by 19 April.';
    }

    part('value').textContent = target.value;
    target.setAttribute('aria-valuetext', target.value + ' credits per day');
    for (const button of root.querySelectorAll('[data-rate]')) {
      const selected = button.dataset.rate === target.value && (button.dataset.wait || '0') === wait.value;
      button.setAttribute('aria-pressed', String(selected));
    }
    part('date').textContent = date;
    wait.setAttribute('aria-valuetext', date);
    const baseline = root.querySelector('.pace-base');
    // Draw only the part that diverges, keeping the shared segment legible.
    const bend = model.path.split(' ')[1];
    const end = cases['520-0'].path.split(' ')[2];
    baseline.setAttribute('points', bend + ' ' + end);
    baseline.setAttribute('visibility', target.value === '520' ? 'hidden' : 'visible');
    part('key-base').hidden = target.value === '520';
    part('path').setAttribute('points', model.path);
    part('cost').textContent = '$' + model.cost;
    part('outcome').textContent = crossing;
    part('total').textContent = 'Selected plan · ' + model.finish + ' credits by 30 April.';
    part('extra').textContent = delay;
    part('action').textContent = action;
    root.dataset.brief = [
      'Separate fictional credit plan · April 2025 · USD',
      '5,600 of 12,000 credits used through 14 April. Last seven days averaged 520 per day.',
      'Model 520 per day until switching to ' + target.value + ' per day on ' + date + '.',
      result + ' Estimated overage $' + model.cost + ' at $0.06 per excess credit.',
      delay, action, 'Simulation only. No change to provider settings.'
    ].filter(Boolean).join('\n');
    if (announce) document.dispatchEvent(new Event('review-change'));
  }

  for (const slider of [target, wait]) slider.addEventListener('input', () => update());
  for (const button of root.querySelectorAll('button')) {
    button.addEventListener('click', () => {
      if (button.dataset.rate) target.value = button.dataset.rate;
      wait.value = button.dataset.wait || '0';
      update();
    });
  }
  function reset() {
    target.value = target.defaultValue;
    wait.value = wait.defaultValue;
    update(false);
  }
  document.addEventListener('review-reset', reset);
  reset();
  part('controls').hidden = false;
})();
