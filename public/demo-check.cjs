// Isolated browser profile. Only the local rehearsal certificate is self-signed.
const assert = require('node:assert/strict');
const engine = process.env.DEMO_BROWSER || 'chromium';
const origin = 'https://127.0.0.1:' + process.argv[2];
assert(/^\d+$/.test(process.argv[2]));
(async () => {
  const browser = await require('playwright')[engine].launch();
  try {
    const p = await browser.newPage({ignoreHTTPSErrors:true});
    const errors = [];
    p.on('pageerror', e => errors.push(e.message));
    await p.route('**/*', route => {
      const request = route.request();
      if (request.url().startsWith(origin + '/') && request.method() === 'GET') return route.continue();
      errors.push('Unexpected request');
      return route.abort();
    });
    await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
    for (const [width,height] of [[320,568],[375,667],[390,844],[430,932],[768,1024],
        [1024,768],[1280,800],[1440,900],[1920,1080],[2560,1440]]) {
      await p.setViewportSize({width,height});
      for (const path of ['/', '/access', '/review','/guide','/trust','/pilot','/original','/missing']) {
        const res = await p.goto(origin+path);
        assert.equal(res.status(), path==='/missing'?404:200);
        assert.match(res.headers()['content-security-policy'],/form-action 'none'/);
        assert.equal(await p.locator('form,input:not([type=range]),iframe').count(),0);
        await p.evaluate(()=>document.fonts.ready);
        if(path==='/review') {
          await p.locator('#next summary').press('Enter');
          assert.match(await p.innerText('#next'), /177,000/);
          await p.locator('[href="#capacity"]').click();
          await p.getByText('Try +50%').click();
          assert.match(await p.innerText('#estimate'),/2,400/);
          await p.locator('.ledger summary').first().press('Enter');
          assert(await p.locator('.peak').isVisible());
          const gap = await p.locator('.ledger summary').first().evaluate(el=>
            el.nextElementSibling.getBoundingClientRect().top - el.getBoundingClientRect().bottom);
          assert(gap>=8,'The evidence touches the keyboard focus ring');
        }
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),width+' '+path);
        if ([390,1440].includes(width)) {
          const issues = await p.evaluate(async()=> (await axe.run(document,{
            runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
          })).violations.map(v=>[v.id,v.nodes[0].target]));
          assert.deepEqual(issues,[],path+JSON.stringify(issues));
          if (process.env.DEMO_SHOTS && ['/','/access','/review','/trust'].includes(path)) {
            await p.screenshot({path:process.env.DEMO_SHOTS+'/'+(path.slice(1)||'home')+width+'.png',fullPage:path!=='/'});
          }
        }
      }
    }
    await p.goto(origin+'/');
    await p.locator('#intro .primary').press('Enter');
    await p.waitForURL(origin+'/review');
    await p.locator('.login').click();
    await p.waitForURL(origin+'/access');
    await p.locator('article .primary').click();
    await p.waitForURL(origin+'/review');
    await p.locator('#more .primary').press('Enter');
    await p.waitForURL(origin+'/access#local');
    assert.match(await p.innerText('#local'), /python3 demo.py/);
    await p.locator('a[href="/review#south-12"]').press('Enter');
    await p.waitForURL(origin+'/review#south-12');
    assert(await p.isVisible('.peak'));
    await p.goBack();
    await p.locator('a[href="/review#next"]').press('Enter');
    await p.waitForURL(origin+'/review#next');
    assert(await p.isVisible('#next table'));
    assert.deepEqual(await p.context().cookies(),[]);
    assert.deepEqual(errors,[]);
    console.log(engine,'80 layouts, 16 axe scans and both account destinations passed');
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
