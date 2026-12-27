// The comparison belongs to history. Prices and workloads stay in this page only.
(() => {
  const root = document.querySelector('.review');
  const options = root.querySelectorAll('[data-show]');
  const pairs = [...root.querySelectorAll('.pair')];
  const chapters = [...root.querySelectorAll('.tools a')];
  // The static page leaves the cited row visible. Restore any incoming fragment below.
  root.querySelector('#provider-12').open = false;
  function showStep(pair, requested) {
    const scenes = pair.querySelectorAll('.scene');
    const step = [1,2].includes(requested) ? requested : 0;
    const stops = pair.querySelector('.stops');
    stops.hidden = false;
    pair.dataset.step = step;
    scenes.forEach((scene, i) => {
      scene.hidden = i !== step;
      stops.children[i].setAttribute('aria-pressed', String(i === step));
    });
    const forward = pair.querySelector('.forward');
    pair.querySelector('.report-link').href = '#report-' + pair.dataset.pair + '-' + (step + 1);
    forward.hidden = false;
    forward.textContent = ['See providers →','Check ' + pair.querySelector('.story').dataset.day + ' →','Open brief →'][step];
    const back = pair.querySelector('.back');
    back.hidden = false;
    back.disabled = step === 0;
    pair.querySelector('.report-link').hidden = step === 2;
  }
  for (const pair of pairs) {
    const move = step => {
      if (step === 3) {
        pair.querySelector('.report-link').click();
        return;
      }
      const id = pair.dataset.pair;
      history.pushState({pair:id,step}, '', '#bills-'+id+'-'+(step+1));
      showStep(pair,step);
      const story = pair.querySelector('.story');
      const {top,bottom} = story.getBoundingClientRect();
      if (top < 0 || bottom > innerHeight) story.scrollIntoView();
    };
    pair.querySelector('.stops').addEventListener('keydown', event => {
      const delta = {ArrowLeft:-1, ArrowRight:1}[event.key];
      if (!delta || event.altKey || event.metaKey || event.ctrlKey) return;
      event.preventDefault();
      const index = Math.max(0,Math.min(2,+pair.dataset.step+delta));
      move(index);
      pair.querySelector('.stops').children[index].focus();
    });
    pair.querySelectorAll('.stops button').forEach((button,i) => {
      button.onclick = () => { if (+pair.dataset.step !== i) move(i); };
    });
    pair.querySelector('.forward').onclick = () => move(+pair.dataset.step+1);
    pair.querySelector('.back').onclick = () => {
      move(+pair.dataset.step-1);
      if (+pair.dataset.step === 0) pair.querySelector('.forward').focus({preventScroll:true});
    };
  }
  const select = (id, step) => {
    const active = pairs.find(pair => pair.dataset.pair === id) || pairs[0];
    for (const pair of pairs) pair.hidden = pair !== active;
    for (const button of options) {
      button.setAttribute('aria-pressed', String(button.dataset.show === active.dataset.pair));
    }
    showStep(active,step);
    document.getElementById('skip-evidence').href = '#south-' + active.dataset.pair;
    const team = document.getElementById('continue-team');
    if (team) team.search = '?pair=' + active.dataset.pair;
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
    // The first provider needs the column dates above it, including at large text sizes.
    const context = evidence?.id.startsWith('provider-') ? evidence.closest('.ledger') : target;
    context.scrollIntoView({block:'start'});
  }
  function restore() {
    const hash = location.hash === "#warning-split" ? "#warning" : location.hash;
    // Only fictional comparison IDs and steps belong in shared links.
    const brief = hash.match(/^#report-(12|13|23)-([123])$/);
    if (brief) {
      select(brief[1], Number(brief[2]) - 1);
      showChapter('');
      root.querySelector('#prepare details').open = false;
      reveal(document.getElementById('report'));
      return;
    }
    const deepLink = hash.match(/^#(bills|south|checks|provider|story)-(12|13|23)(?:-([123]))?$/);
    const step = deepLink?.[1] === 'bills' ? Number(deepLink[3] || 1)-1 : history.state?.step;
    select(deepLink?.[2] || history.state?.pair, step);
    showChapter(hash);
    if (deepLink?.[1] === 'bills') return;
    const target = document.getElementById(hash.slice(1));
    if (deepLink && !target) return;
    if (deepLink && deepLink[1] !== 'story') {
      target.closest('.pair').querySelector('.return').hidden = false;
    }
    if (deepLink?.[1] === 'story') {
      target.scrollIntoView();
      target.querySelector('[aria-pressed=true]').focus({preventScroll:true});
      return;
    }
    if (target && root.contains(target) && (deepLink || target.getClientRects().length)) reveal(target);
  }
  for (const button of options) button.addEventListener('click', () => {
    const pair = button.dataset.show;
    if (button.getAttribute('aria-pressed') === 'true') return;
    history.pushState({pair}, '', '#bills-' + pair);
    select(pair);
    showChapter('');
  });
  const links = root.querySelectorAll('a[href^="#"]');
  links.forEach((link, index) => link.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const {pair,step} = root.querySelector('.pair:not([hidden])').dataset;
    let hash = link.getAttribute('aria-expanded') === 'true' ? '#plans' : link.hash;
    if (hash === '#bills') hash = '#story-' + pair;
    // Browser Back should restore the actual citation, not leave focus in its evidence.
    history.replaceState({...history.state, from:index}, '');
    history.pushState({pair,step:+step}, '', hash);
    restore();
  }));
  window.addEventListener('popstate', event => {
    restore();
    let origin = links[event.state?.from];
    if (origin?.hidden) origin = origin.closest('.pair')?.querySelector('.forward');
    if (origin?.getClientRects().length) origin.focus({preventScroll:true});
  });
  restore();
  document.getElementById('restart').addEventListener('click', () => {
    history.replaceState(null, '', '#overview');
    for (const item of root.querySelectorAll('details')) item.open = false;
    for (const link of root.querySelectorAll('.return')) link.hidden = true;
    document.dispatchEvent(new Event('review-reset'));
    restore();
    root.scrollIntoView();
  });
  document.getElementById('choices').hidden = false;
  document.getElementById('restart').hidden = false;
})();
