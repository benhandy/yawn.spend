// Disposable team demo only. Called after the original team journey.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const [url,engine='chromium',out] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/.test(url));
(async()=>{
 const browser = await require('playwright')[engine].launch();
 try {
  const p = await browser.newPage({reducedMotion:'reduce'});
  p.setDefaultTimeout(8000);
  const errors = [];
  p.on('pageerror', e => errors.push(e.message));
  await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  async function inspect(name) {
   // A download and a fragment link keep the current document. Chromium can
   // clear its navigation lifecycle flags without ever firing another load.
   if (name === 'outbox') {
     await p.waitForFunction(() => document.readyState === 'complete');
     await p.locator('#history-watch #local-outbox[open] > p').waitFor({state:'visible'});
     assert.match(await p.innerText('#local-outbox'), /Workspace owner only · No email sent/);
   } else {
     await p.waitForLoadState('load');
   }
   await p.locator('.monitor').waitFor();
   for (const width of [320,390,768,1280,1440,1920]) {
    await p.setViewportSize({width,height:width<500?844:960});
    const targets = await p.evaluate(async()=>{
      await document.fonts.ready;
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      return [...document.querySelectorAll('header nav a, .monitor button')].flatMap(node=>{
        const {width,height}=node.getBoundingClientRect();
        return node.getClientRects().length && (width<44 || height<44) ? [[node.textContent,width,height]] : [];
      });
    });
    assert.deepEqual(targets,[],name+' '+width+' target size '+JSON.stringify(targets));
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' '+width);
    if ([390,1440].includes(width)) {
      if(name==='confidence') await p.locator('#forecast-check').evaluate(n=>n.scrollIntoView());
      if(out) await p.screenshot({path:out+'/'+name+width+'.png'});
      const issues = await p.evaluate(async()=> (await axe.run(document,{
        runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
      })).violations.map(v=>[v.id,v.nodes.map(n=>[n.target,n.failureSummary])]));
      assert.deepEqual(issues,[],name+" "+width+" "+JSON.stringify(issues));
    }
   }
   console.log(engine,name,'6 widths, 2 axe scans passed');
  }
  async function open(seat) {
   await p.goto(url);
   await p.locator('button[value="'+seat+'"]').press('Enter');
   await p.locator('nav a[href="/budget/"]').click();
  }
  const signOut=()=>p.locator('form[action="/logout/"] button').click();
  await open('aster-owner');
  if (process.env.CHECK_RESTART) {
    assert.match(await p.innerText('main'),/Review scheduled work/);
    return;
  }
  if (await p.isVisible('[value=example]')) {
    await inspect('setup');
    // The optional example needs an explicit start on an empty demo budget.
    await signOut();
    await p.goto(url);
    await p.locator('[value=aster-budget]').press('Enter');
    await p.locator('[value=batch-example]').press('Enter');
    await p.locator('.batch-impact a').press('Enter');
    await p.locator('#workload:focus').waitFor();
    assert.match(await p.innerText('#workload'), /300,000.*10,000 left/);
    assert.match(await p.innerText('.facts'), /200,000/);
    await inspect('finished-workload');
    const back = p.locator('#workload > .return-summary');
    await back.waitFor({state:'visible'});
    await back.press('Enter');
    await p.locator('#budget-summary:focus').waitFor();
    await p.locator('.batch-impact a').press('Enter');
    await p.locator('#workload:focus').waitFor();
    await p.getByText('Change this assumption',{exact:true}).press('Enter');
    await p.selectOption('#job-status','recurring');
    await p.fill('#job-next',await p.locator('#job-next').getAttribute('max'));
    await p.check('[name=replace]');
    await p.check('form:has(#job-ref) [name=confirm]');
    await p.locator('[value=workload]').press('Enter');
    await p.locator(".batch-impact").filter({hasText:"once more"}).waitFor();
    assert.match(await p.innerText('.batch-impact'), /50,000 over/);
    await p.locator('#terms-panel > summary').press('Enter');
    await p.getByText('End this cycle',{exact:true}).press('Enter');
    await p.check('#terms-panel [name=confirm]');
    await p.locator('[value=archive]').press('Enter');
    await p.locator('[value=example]').waitFor();
    await p.locator('[value=example]').press('Enter');
  }
  await inspect('warning-owner');
  await p.locator('#analysis > summary').press('Enter');
  const record = p.locator('#issued summary');
  await record.press('Enter');
  assert.match(await p.innerText('#issued'),/First forecast · outlook \$215,500/);
  assert.match(await p.innerText('#issued'),/First local projection notice/);
  await record.press('Enter');
  assert.match(await p.innerText('main'),/35,500[\s\S]*215,500/);
  const check = p.locator('#forecast-check summary');
  await check.press('Enter');
  assert.equal(await p.locator('#forecast-check li:visible').count(),7);
  await inspect('confidence');
  await check.press('Enter');
  await p.locator('#target-form > summary').press('Enter');
  await p.fill('#target','5000');
  await p.locator('[value=compare]').press('Enter');
  assert.match(await p.innerText('#decision'),/167,500[\s\S]*188,500[\s\S]*8,500/);
  await inspect('timing');
  if (await p.isVisible('[value=ack]')) {
    await p.locator('[value=ack]').click();
    await p.getByText('Acknowledged · risk still open').waitFor();
  }
  await p.locator('#decision-form > summary').press('Enter');
  await p.fill('#note','Review scheduled work');
  await p.locator('[value=note]').click();
  const pending = p.waitForEvent('download');
  await p.locator('[value=export]').click();
  const file = await pending;
  const text = fs.readFileSync(await file.path(),'utf8');
  assert.match(text,/Review scheduled work/);
  assert.match(text,/Forecasts as issued/);
  assert.match(text,/35,500/);
  assert.match(text,/Average absolute miss .*7 next-day checks/);
  assert.equal((text.match(/ · absolute miss /g)||[]).length,7);
  if(out) fs.writeFileSync(out+'/budget.txt',text);
  await p.locator('a[href="#history-watch"]').press('Enter');
  await p.locator('#history-watch').waitFor();
  await p.locator('#history-watch details').filter({hasText:'Local outbox'}).last().locator('summary').first().click();
  await inspect('outbox');
  await signOut();
  await open('aster-reviewer');
  assert.doesNotMatch(await p.textContent('#issued'),/First local projection notice/);
  assert.match(await p.innerText('main'),/Acknowledged/);
  assert.equal(await p.locator('[value=note], [value=save], [value=archive], [value=ack]').count(),0);
  assert.doesNotMatch(await p.textContent('main'),/Local outbox/);
  await inspect('read-only');
  await signOut();
  await open('birch-owner');
  assert.doesNotMatch(await p.textContent('main'),/35,500|Review scheduled work/);
  assert.deepEqual(errors,[]);
  console.log('Budget journey passed',engine);
 } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
