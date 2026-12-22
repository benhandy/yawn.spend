// A scripted return is never a participant, a sign-off or a sale.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
assert.equal(process.cwd(), process.env.YAWN_DISPOSABLE);
const panel = require('../evaluation/cycles/panel.json');
const passwords = require('../private/enterprise/credentials.json');
const base = 'http://127.0.0.1:' + Number(process.argv[2]) + '/';
const out = process.env.CYCLE_OUTPUT;
const money = n => (n<0?'-':'') + Math.floor(Math.abs(n)/100) + '.' + String(Math.abs(n)%100).padStart(2,'0');
const signed = n => (n>0?'+':'') + money(n);
const expected = {lake:/disagrees/, reed:/Missing charges/, opal:/Duplicate charge/, vale:/same number/};

async function login(browser,b,role) {
  const p = await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
  p.setDefaultTimeout(10000);
  await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  const email = role+'@'+b.id+'.test';
  await p.goto(base+'login/');
  await p.fill('[name=username]',email);
  await p.fill('[name=password]',passwords[email]);
  await p.click('button.primary');
  await p.click('[value=open]');
  assert((await p.innerText('footer')).includes(b.name));
  assert.equal(await p.locator('#upload').count(),role==='owner'?1:0);
  return p;
}
async function close(p) {
  await p.click('form[action="/logout/"] button');
  await p.context().close();
}
async function inspect(p,name) {
  await p.waitForLoadState("load");
  for(const width of [320,390,768,1280,1920,1440]) {
    await p.setViewportSize({width,height:900});
    await p.evaluate(()=>document.fonts.ready);
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+width);
    if([390,1440].includes(width)) {
      if(out) await p.screenshot({path:out+'/'+name+width+'.png',fullPage:true});
      assert.deepEqual(await p.evaluate(async()=> (await axe.run(document,{
        runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
      })).violations.map(v=>[v.id,v.nodes.map(n=>n.target)])),[],name+width);
    }
  }
}
async function submit(p,file) {
  await p.setInputFiles('#file','evaluation/cycles/'+file);
  await p.click('#upload button');
  await p.waitForSelector('#import-result',{timeout:30000});
}
async function save(p) {
  await p.check('[name=scope]');
  await p.click('form[action="/save/"] button');
}
async function trace(p,b,rows) {
  for(const [i,n] of rows.entries()) {
    const d = p.locator('#evidence details').nth(i);
    await d.locator('summary').click();
    const row = d.locator('tbody tr').filter({has:p.getByRole('rowheader',{name:String(n),exact:true})});
    assert.equal(await row.locator('td').nth(1).innerText(),b.provider);
    await d.locator('summary').click();
  }
}
async function cycle(browser,b) {
  const p = await login(browser,b,'owner'), r = await login(browser,b,'reviewer');
  assert.equal(await r.innerText('.drivers tfoot td'),money(b.before));
  const start = performance.now();
  await submit(p,b.hold || b.second);
  let hold = null, heldAt = null;
  if(b.hold || !b.eligible) {
    hold = await p.innerText('[role=alert]');
    assert.match(hold,expected[b.id]);
    heldAt = Math.round(performance.now()-start);
    if(b.recovery==='assisted') console.log('Scripted guidance: regenerate all days from source.');
    await r.reload();
    assert.equal(await r.innerText('.drivers tfoot td'),money(b.before));
    if(!b.eligible || b.recovery==='unresolved') {
      assert.equal(await r.locator('a[href^="/check/"]').count(),0);
      const elapsed = Math.round(performance.now()-start);
      await inspect(p,b.id);
      await close(p); await close(r);
      return {id:b.id,eligible:b.eligible,hold,heldAt,elapsed,matched:false};
    }
    await p.click('a[href="/#upload"]');
    await submit(p,b.second);
    assert.equal(await p.locator('[name=scope]').count(),1);
  }
  await save(p);
  await r.reload();
  const delta = b.after-b.before;
  assert.deepEqual(await r.locator('.drivers tfoot td').allInnerTexts(),
                   [money(b.before),money(b.after),signed(delta)]);
  assert.equal(await r.innerText('.drivers tbody tr:first-child td:last-child'),signed(b.delta));
  assert.equal(await r.innerText('.drivers tbody tr:last-child td:last-child'),signed(delta-b.delta));
  await r.click('a[href^="/check/"]');
  const check = r.url();
  await trace(r,b,[b.row1,b.row2]);
  await r.selectOption('[name=provider]',b.provider);
  await r.fill('[name=amount]',signed(b.delta));
  await r.fill('[name=earlier]',String(b.row1));
  await r.fill('[name=later]',String(b.row2));
  await r.click('button.primary');
  assert.equal(await r.innerText('h1'),'Figures match.');
  const elapsed = Math.round(performance.now()-start);
  const brief = new URL(await r.getAttribute('a[href^="/brief/"]','href'),base).href;
  const text = await (await r.request.get(brief)).text();
  assert(text.includes('Net change   '+b.currency+' '+signed(delta)));
  assert(!text.includes(b.provider) && text.includes('('+signed(b.delta)+')'));
  for(const i of [1,2]) assert(text.includes('Export '+i+' · source rows 13\n'));
  assert.equal(text.includes('reported charges only'),b.id==='lake');
  if(b.id==='elm') {
    await inspect(r,'matched');
    await r.goto(check);
    await inspect(r,'check');
    await r.selectOption('[name=provider]',b.provider);
    await r.fill('[name=amount]',signed(b.delta));
    await r.fill('[name=earlier]','12');
    await r.fill('[name=later]',String(b.row2));
    await r.click('button.primary');
    assert.match(await r.innerText('[role=alert]'),/earlier export/);
    await inspect(r,'retry');
    await r.fill('[name=earlier]',String(b.row1));
    await r.click('button.primary');
    assert.equal(await r.innerText('h1'),'Figures match.');
    await r.goto(base);
    await inspect(r,'return');
  }
  await close(p); await close(r);
  return {id:b.id,eligible:true,hold,heldAt,elapsed,matched:true,assisted:b.recovery==='assisted',brief,check};
}

(async()=>{
  const browser = await chromium.launch();
  try {
    for(const b of panel) {
      const p = await login(browser,b,'owner');
      assert.equal(await p.locator('.drivers').count(),0);
      await submit(p,b.first);
      await save(p);
      await close(p);
      const r = await login(browser,b,'reviewer');
      assert.equal(await r.innerText('.drivers tfoot td'),money(b.before));
      if(b.provider) await trace(r,b,[b.row1]);
      if(b.id==='elm') await inspect(r,'baseline');
      await close(r);
      console.log(b.id,'baseline reopened');
    }
    const results = [];
    for(const b of panel) {
      results.push(await cycle(browser,b));
      console.log(b.id,'second cycle verified');
    }
    const owner = await login(browser,panel[0],'owner');
    const other = await login(browser,panel[1],'reviewer');
    for(const key of ['check','brief']) assert.equal((await other.request.get(results[0][key])).status(),409);
    await owner.goto(base+'delete/');
    await owner.check('[name=confirm]');
    await owner.click('button.primary');
    assert.equal((await owner.request.get(results[0].brief)).status(),404);
    assert.equal((await owner.request.get(results[0].check)).status(),409);
    assert.equal((await other.request.get(results[1].brief)).status(),200);
    await close(owner); await close(other);
    const eligible = results.filter(r=>r.eligible), good = eligible.filter(r=>r.matched);
    const times = good.map(r=>r.elapsed).sort((a,b)=>a-b);
    const counts = [results.length,eligible.length,good.length,good.filter(r=>!r.assisted).length,
                    good.filter(r=>!r.hold).length,good.filter(r=>r.hold).length,eligible.filter(r=>r.hold).length];
    assert.deepEqual(counts,[5,4,3,2,1,2,3]);
    const report = {synthetic:true, medianAutomationMs:times[1], unassisted:counts[3],
      firstPass:counts[4], recovered:counts[5], correctable:counts[6], eligible:eligible.length,
      correct:good.length, targetMet:good.length*100>=80*eligible.length,
      results:results.map(({brief,check,...facts})=>facts)};
    console.log(JSON.stringify(report));
    if(out) fs.writeFileSync(out+'/scores.json',JSON.stringify(report,null,2));
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
