// Run against the untouched fictional rehearsal from bash scripts/stage.sh.
// Output contains synthetic aggregates only. Never run against a customer system.
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const site = 'http://127.0.0.1:8770/';
const base = 'http://127.0.0.1:8771/';
const metrics = {};
const steps = {};
const tabs = [];

async function run(p) {
  p.setDefaultTimeout(8000);
  await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  async function measure(key, fn) {
    const start = performance.now();
    await fn();
    steps[key] = Math.round(performance.now() - start);
  }
  async function enter(item, fragment=false) {
    for (let i=0; i<40; i++) {
      if (await item.evaluate(el => el === document.activeElement)) {
        tabs.push(i);
        if (fragment) await p.keyboard.press('Enter');
        else await Promise.all([p.waitForNavigation(), p.keyboard.press('Enter')]);
        return;
      }
      await p.keyboard.press('Tab');
    }
    throw Error('Keyboard route interrupted');
  }
  async function view(name) {
    await p.evaluate(() => document.fonts.ready);
    for (const [width,height] of [[390,844],[1440,900]]) {
      await p.setViewportSize({width,height});
      const key = name+width;
      metrics[key] = await p.evaluate(async () => {
        const main = document.querySelector('main');
        const controls = main.querySelectorAll('a,summary,button,input:not([type=hidden]),select');
        const audit = await axe.run({runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']});
        return {
          words: main.innerText.trim().split(/\s+/).length,
          actions: [...controls].filter(el => el.getClientRects().length).length,
          overflow: document.documentElement.scrollWidth-innerWidth,
          axe: audit.violations.map(v => v.id)
        };
      });
      assert.equal(metrics[key].overflow,0,key);
      assert.deepEqual(metrics[key].axe,[],key);
    }
    await p.setViewportSize({width:390,height:844});
  }
  await measure('home', () => p.goto(site));
  await view('home');
  await measure('demo', async () => {
    await enter(p.locator('a[href="/review.html"]').first());
    await p.locator('.pair:visible h2').waitFor();
    assert.match(await p.innerText('.pair:visible h2'), /64,000/);
  });
  await view('example');
  await enter(p.locator('a.skip[href="#content"]'),true);
  await enter(p.locator('#skip-evidence'),true);
  await p.waitForSelector('#south-12:visible');
  await p.goto(base+'signup/');
  await view('signup');
  await p.goto(base+'login/');
  await view('login');
  await enter(p.locator('a[href="/oidc/start/login/"]'));
  await enter(p.getByRole('button',{name:'owner@orbit.test',exact:true}));
  await enter(p.getByRole('button',{name:'Verify and continue'}));
  await view('choose');
  await measure('budgetRisk', async () => {
    await enter(p.getByRole('button',{name:/Open Orbit Research/}));
    assert.match(await p.innerText('main'), /Both estimates exceed budget[\s\S]+84,500 over[\s\S]+35,100 over[\s\S]+87,100/);
  });
  await view('research');
  await measure('acceptedDays', async () => {
    await p.locator('.day-facts summary').first().press('Enter');
    assert.match(await p.innerText('.day-rows'), /4,100/);
  });
  await measure('methodChange', async () => {
    await p.locator('.decision-delta summary').press('Enter');
    assert.match(await p.innerText('.decision-delta'), /215,500 to .215,100/);
  });
  await p.goto(base+'budget/');
  await view('budget');
  await p.goto(base+'choose/');
  await measure('discrepancy', async () => {
    await enter(p.getByRole('button',{name:/Open Orbit Production/}));
    assert.match(await p.innerText('main'), /2,400 unexplained[\s\S]+198,400[\s\S]+196,000/);
  });
  await view('production');
  await enter(p.locator('a.day-action'));
  await view('close');
  await measure('bothRows', async () => {
    await p.locator('.difference summary').press('Enter');
    assert.match(await p.innerText('.difference'), /All providers[\s\S]+7000[\s\S]+9400/);
  });
  await measure('brief', async () => {
    const dl = p.waitForEvent('download');
    await p.locator('button[value=export]').press('Enter');
    assert.equal(await (await dl).failure(),null);
  });
  await p.goto(base+'capacity/');
  await view('capacity');
  await p.locator('form[action="/logout/"] button').first().click();
  console.log(JSON.stringify({metrics,tabs,scriptedMilliseconds:steps},null,2));
}

(async () => {
  const browser = await chromium.launch();
  try {
    await run(await browser.newPage({reducedMotion:'reduce',viewport:{width:390,height:844}}));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode=1; });
