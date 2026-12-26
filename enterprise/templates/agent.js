(() => {
  // The server computed every stop with the same exact arithmetic used on reopen.
  const estimates = JSON.parse(document.getElementById('capacity-projections').textContent);
  const slider = document.getElementById('id_growth');
  const values = document.querySelectorAll('.capacity [data-value]');
  function update() {
    const result = estimates[slider.value];
    slider.setAttribute('aria-valuetext', result.growth + ', ' + result.tasks_day + ' tasks per day');
    for (const cell of values) cell.textContent = result[cell.dataset.value];
    for (const button of document.querySelectorAll('.capacity [data-growth]')) {
      button.setAttribute('aria-pressed', String(button.dataset.growth === slider.value));
    }
    document.getElementById('cap-total').setAttribute('width', result.width);
    document.getElementById('cap-extra').setAttribute('width', result.excess_width);
  }
  for (const button of document.querySelectorAll('.capacity [data-growth]')) {
    button.hidden = false;
    button.addEventListener('click', () => {
      slider.value = button.dataset.growth;
      update();
      slider.focus();
    });
  }
  slider.addEventListener('input', update);
  window.addEventListener('pageshow', update);
  update();
})();
