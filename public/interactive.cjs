// node public/interactive.cjs [standalone review URL]. Defaults to the offline file.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {pathToFileURL} = require('node:url');
const engine = process.env.ENGINE || 'chromium';
const source = process.argv[2] || pathToFileURL('reports/yawn-spend.html').href;
const out = process.env.REVIEW_SHOTS;

(async () => {
  const browser = await require('playwright')[engine].launch();
  try {
    const p = await browser.newPage({reducedMotion:'reduce'});
    p.setDefaultTimeout(5000);
    const errors = [];
    p.on('pageerror', e => errors.push(e.message));
    p.on('request', r => {
      const url = r.url();
      if (url === source || url.startsWith('data:') || url.startsWith('blob:')) return;
      if (source.startsWith('file:') || new URL(url).origin !== new URL(source).origin) errors.push(url);
    });
    await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
    const fits = async () => assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    for (const width of [1440,390,320,768,1280,1920]) {
      await p.setViewportSize({width,height:width < 500 ? 844 : 960});
      const capture = async (name, selector) => {
        if (out && [1440,390].includes(width)) await p.locator(selector).screenshot({path:out+'/'+name+width+'.png'});
      };
      const start = Date.now();
      await p.goto(source);
      await p.waitForSelector('#save');
      await p.evaluate(() => document.fonts.ready);
      const ready = Date.now()-start;
      await fits();
      await p.locator('.ledger summary').first().press('Enter');
      assert(await p.isVisible('.peak'));
      const trace = Date.now()-start;
      const warning = p.locator('#watch-result');
      assert.match(await warning.innerText(), /Projected overage · \$35,500/);
      await p.locator('[data-stage="0"]').press('Enter');
      assert.match(await warning.innerText(), /135,000 projected/);
      await p.locator('[data-stage="1"]').press('Enter');
      assert.match(await warning.innerText(), /35,500[\s\S]*26 April[\s\S]*215,500/);
      await p.locator('[data-delay="0"]').press('Enter');
      assert.match(await warning.innerText(), /167,500/);
      await p.locator('[data-delay="7"]').press('Enter');
      assert.match(await warning.innerText(), /188,500[\s\S]*21,000[\s\S]*8,500/);
      await fits();
      await capture('warning','#warning');
      await p.locator('[data-stage="2"]').click();
      assert.match(await warning.innerText(), /122,500/);
      await p.locator('[data-stage="3"]').click();
      assert.match(await warning.innerText(), /167,500 at close[\s\S]*12,500 under/);
      await capture('evidence','.pair:not([hidden])');
      await p.locator('.hold summary').press('Enter');
      assert.match(await p.innerText('.hold'), /291,000.01/);
      await capture('hold','.hold');
      await p.locator('[data-show="23"]').press('Enter');
      assert.match(await p.innerText('.pair:visible'), /21,000/);
      await p.locator('[data-show="13"]').click();
      assert.match(await p.textContent('#copy'), /\+43000.00/);
      await p.goBack();
      assert.match(await p.textContent('#copy'), /-21000.00/);
      await p.goForward();
      assert.match(await p.textContent('#copy'), /\+43000.00/);
      await p.reload();
      await p.waitForSelector('[data-pair="13"]:visible');
      await p.locator('[data-show="23"]').click();
      await p.locator('.pair:visible summary').first().press('Enter');
      await p.locator('.pair:visible .pair-days summary').press('Enter');
      await fits();
      await p.locator('.tools a').first().press('Enter');
      assert.equal(await p.evaluate(()=>document.activeElement.id), 'forecast');
      assert.equal(await p.innerText('#pace-cost'),'$115.20');
      await p.locator('[data-wait="7"]').press('Enter');
      assert.equal(await p.innerText('#pace-cost'),'$50.40');
      await p.locator('[data-rate="400"]:not([data-wait])').press('Enter');
      assert.equal(await p.innerText('#pace-cost'),'$0.00');
      await p.locator('[data-wait="7"]').click();
      assert.equal(await p.innerText('#pace-cost'),'$50.40');
      await capture('forecast','#forecast');
      await p.locator('[data-pace="900"]').click();
      assert.match(await p.innerText('#demand'), /10,800.*1,600/);
      await capture('capacity','#capacity');
      const download = p.waitForEvent('download');
      await p.locator('#save').click();
      const file = await download;
      const text = fs.readFileSync(await file.path(),'utf8');
      assert.equal(text,await p.textContent('#copy'));
      for (const value of ['-21000.00','50.40','2,400','1,600','22 April','row 86']) assert(text.includes(value), value);
      assert.doesNotMatch(text,/South|Harbor|North|64000\.00/);
      console.log(engine,width,{ready,trace,journey:Date.now()-start});
      await capture('brief','#report');
      if ([390,1440].includes(width)) {
        const issues = await p.evaluate(async () => (await axe.run(document, {
          runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
        })).violations.map(v=>[v.id,v.nodes.map(n=>n.target)]));
        assert.deepEqual(issues,[]);
        if (out && width===1440 && engine==='chromium') await p.pdf({path:out+'/brief.pdf',format:'A4'});
      }
      await p.locator('#restart').click();
      assert.match(await warning.innerText(), /35,500/);
      assert.equal(await p.locator('[data-impact]:visible').count(),0);
      assert.match(await p.textContent('#copy'), /\+64000.00/);
      assert.equal(await p.innerText('#pace-cost'),'$115.20');
      assert.equal(await p.inputValue('#volume'),'600');
      assert.equal(await p.locator('details[open]').count(),0);
      await p.evaluate(()=>document.documentElement.style.fontSize='200%');
      await fits();
    }
    const basic = await browser.newPage({javaScriptEnabled:false});
    await basic.goto(source);
    assert(await basic.isVisible('#fallback a'));
    assert.match(await basic.innerText('#forecast'),/115.20/);
    assert.deepEqual(errors,[]);
    console.log('Interactive review passed', engine);
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
