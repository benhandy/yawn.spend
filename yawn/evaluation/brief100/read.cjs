// Measure two seeded fictional Cedar demos with this same script, separately.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const [out, base, site] = process.argv.slice(2);
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+\/demo\/$/);
assert.match(site, /^http:\/\/127\.0\.0\.1:\d+\/$/);

function measure() {
  const main = document.querySelector('main') || document.body;
  const words = s => s.trim().split(/\s+/).filter(Boolean).length;
  // A closed details descendant can retain a box under content-visibility.
  const shown = node => node.checkVisibility({visibilityProperty:true}) &&
    !node.closest('details:not([open]) > :not(summary)');
  const panels = [...main.querySelectorAll('.chapters .spread')].filter(shown);
  const controls = [...main.querySelectorAll('a,button,input,summary,select')].filter(shown);
  return {
    words: words(main.innerText),
    secondary: words(main.innerText) - panels.reduce((n, panel) => n+words(panel.innerText),0),
    controls: controls.length,
    height: document.documentElement.scrollHeight,
    overflow: document.documentElement.scrollWidth - innerWidth,
  };
}

(async () => {
  const browser = await chromium.launch();
  const data = {};
  try {
    fs.mkdirSync(out, {recursive:true});
    for (const width of [1440,390]) {
      const p = await browser.newPage({viewport:{width,height:width===390?844:900},reducedMotion:'reduce'});
      const take = async (name, path, fullPage=true) => {
        if (path) await p.goto(new URL(path,base).href);
        await p.evaluate(()=>document.fonts.ready);
        const id = name+width;
        data[id] = await p.evaluate(measure);
        assert.equal(data[id].overflow,0,id);
        await p.screenshot({path:out+'/'+id+'.png',fullPage});
      };
      await take('hero',site,false);
      await take('public',site+'review.html',false);
      await take('welcome',base);
      await p.click('[value=cedar-monthly]');
      await p.waitForSelector('.journal');
      await take('month');
      await p.locator('.chapters').press('ArrowRight');
      await take('ai',null,false);
      await p.locator('#inspect').press('Enter');
      await p.waitForSelector('#proof .charge');
      await take('proof',null,false);
      await p.keyboard.press('Escape');
      await p.waitForFunction(()=>!history.state?.evidence);
      const routes = {budget:'/budget/',agent:'/capacity/',spending:'/',team:'/team/',account:'/account/',business:'/choose/'};
      for (const [name,path] of Object.entries(routes)) await take(name,path);
      await p.close();
    }
    fs.writeFileSync(out+'/metrics.json',JSON.stringify(data,null,2));
    console.table(data);
  } finally {
    await browser.close();
  }
})().catch(e=>{ console.error(e); process.exitCode=1; });
