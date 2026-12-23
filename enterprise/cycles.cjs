// A scripted return is never a participant, a sign-off or a sale.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
assert.equal(process.cwd(), process.env.YAWN_DISPOSABLE);
const panel = require('../evaluation/cycles/panel.json');
const {base,out,money,signed,login,close,inspect,submit,save} = require('./panel.cjs');
const responsive = process.argv[3]==='responsive';
const preflight = process.argv[3]==='preflight';
const selfServe = preflight || process.argv[3]==='owner';
const protocol = preflight?'preflight':selfServe?'owner':responsive?'responsive':'frozen';
const independent = selfServe ? require('./owner_panel.cjs') : null;
if(selfServe) for(const id of ['reed','lake']) assert(!fs.existsSync('evaluation/cycles/'+id+'-2.csv'));
assert(!fs.existsSync('evaluation/cycles/opal-2.csv'));
const expected = {lake:/disagrees/, reed:/Missing charges/, opal:/Duplicate charge/, vale:/same number/};

async function trace(p,b,rows) {
  for(const [i,n] of rows.entries()) {
    const d = p.locator('#evidence details').nth(i);
    await d.locator('summary').click();
    const row = d.locator('tbody tr').filter({has:p.getByRole('rowheader',{name:String(n),exact:true})});
    assert.equal(await row.locator('td').nth(1).innerText(),b.provider);
    await d.locator('summary').click();
  }
}
async function sourceReply(p,r,b,capture) {
  const held = p.url();
  assert.equal((await r.request.get(held)).status(),403);
  assert.equal(await r.locator('a[href^="/check/"]').count(),0);
  await p.click('.fallback summary');
  const request = await p.innerText('#source-request');
  await capture('request');
  await p.click('main a[href="/"]');
  assert.equal(await p.innerText('.drivers tfoot td'),money(b.before));
  assert.equal(await r.locator('.source-return').count(),0);
  await capture('resume');
  const {respond} = require('./source_reply.cjs');
  assert.throws(()=>respond(request.replace('Rows 13','Rows 12')));
  assert.throws(()=>respond(request.replace('70.00','71.00')));
  assert.throws(()=>respond(request.replace('Lark','Shore')));
  assert.throws(()=>respond(request.replace('USD','EUR')));
  const reply = respond(request);
  assert.equal(reply.count,1);
  await p.getByRole('link',{name:/Resume CSV check/}).click();
  assert.equal(p.url(),held);
  await p.click('.fallback summary');
  assert.equal(await p.innerText('#source-request'),request);
  assert.equal(await p.inputValue('[name=decision]'),'');
  await p.selectOption('[name=decision]','single');
  await p.setInputFiles('#repair [type=file]',reply.file);
  await p.check('[name=confirmed]');
  await p.focus('#repair button');
  await p.keyboard.press('Enter');
  await p.waitForSelector('#import-result',{timeout:30000});
  assert.match(await p.innerText('.notice'),/source decision/);
  await r.reload();
  assert.equal(await r.innerText('.drivers tfoot td'),money(b.before));
  assert.equal(await r.locator('a[href^="/check/"]').count(),0);
  await capture('reply');
}

async function cycle(browser,b) {
  const p = await login(browser,b,'owner'), r = await login(browser,b,'reviewer');
  assert.equal(await r.innerText('.drivers tfoot td'),money(b.before));
  let start = performance.now();
  async function capture(name) {
    const pause = performance.now();
    await inspect(p,name);
    start += performance.now()-pause;
  }
  const requests=[];
  p.on('request',request=>requests.push([request.method(),new URL(request.url()).pathname]));
  let preparation;
  if(preflight) {
    preparation=await independent.prepare(p,b.id,b.hold || b.second,capture);
    assert.deepEqual(requests,[], 'Preparation must stay in the browser');
    await p.locator(preparation.paired?'#pair-check button':'#upload button').press('Enter');
    await p.waitForSelector('#import-result',{timeout:30000});
    const posts=requests.filter(([method])=>method==='POST');
    preparation.submissions=posts.length;
    assert.deepEqual(posts,[['POST','/preview/']]);
    if(b.eligible) assert.equal(await p.locator('[name=scope]').count(),1);
  } else await submit(p,b.hold || b.second);
  const help=[];
  let hold = null, heldAt = null;
  if((!preflight && b.hold) || !b.eligible) {
    hold = await p.innerText('[role=alert]');
    assert.match(hold,expected[b.id]);
    heldAt = Math.round(performance.now()-start);
    if(!selfServe && b.recovery==='assisted') {
      console.log('Scripted guidance: regenerate all days from source.');
      help.push('operator prompt');
    }
    await r.reload();
    assert.equal(await r.innerText('.drivers tfoot td'),money(b.before));
    if(selfServe && b.eligible) {
      await capture(b.id+'-guide');
      await independent.recover(p,b.id);
      await r.reload();
      assert.equal(await r.innerText('.drivers tfoot td'),money(b.before));
      assert.equal(await r.locator('a[href^="/check/"]').count(),0);
      assert.equal(await p.locator('.fallback[open]').count(),0);
    } else if(responsive && b.id==='opal') {
      help.push('billing reply');
      await sourceReply(p,r,b,capture);
    } else if(!b.eligible || b.recovery==='unresolved') {
      assert.equal(await r.locator('a[href^="/check/"]').count(),0);
      const elapsed = Math.round(performance.now()-start);
      await inspect(p,b.id);
      await close(p); await close(r);
      return {id:b.id,eligible:b.eligible,hold,heldAt,elapsed,matched:false,preparation};
    } else {
      await p.click('.fallback summary');
      const request = await p.innerText('#source-request');
      assert.match(request,b.id==='lake'?/410.01.*410.00/:/2026-08-17/);
      if(responsive) await capture(b.id+'-request');
      await p.click('a[href="/#upload"]');
      await submit(p,b.second);
    }
    assert.equal(await p.locator('[name=scope]').count(),1);
  }
  await save(p);
  if(b.id==='opal') assert.equal(await p.locator('.source-return').count(),0);
  await r.reload();
  const delta = b.after-b.before;
  assert.deepEqual(await r.locator('.drivers tfoot td').allInnerTexts(),
                   [money(b.before),money(b.after),signed(delta)]);
  assert.equal(await r.innerText('.drivers tbody tr:first-child td:last-child'),signed(b.delta));
  assert.equal(await r.innerText('.drivers tbody tr:last-child td:last-child'),signed(delta-b.delta));
  await r.click('a[href^="/check/"]');
  const check = r.url();
  const expectedAnswer={provider:b.provider,amount:signed(b.delta),earlier:String(b.row1),later:String(b.row2)};
  const answer=selfServe?await independent.answer(r):expectedAnswer;
  if(!selfServe) await trace(r,b,[b.row1,b.row2]);
  await r.selectOption('[name=provider]',answer.provider);
  for(const key of ['amount','earlier','later']) await r.fill('[name='+key+']',answer[key]);
  await r.click('button.primary');
  assert.equal(await r.innerText('h1'),'Figures match.');
  assert.deepEqual(answer,expectedAnswer);
  const elapsed = Math.round(performance.now()-start);
  const brief = new URL(await r.getAttribute('a[href^="/brief/"]','href'),base).href;
  const text = await (await r.request.get(brief)).text();
  assert(text.includes('Net change   '+b.currency+' '+signed(delta)));
  assert(!text.includes(b.provider) && text.includes('('+signed(b.delta)+')'));
  for(const i of [1,2]) assert(text.includes('Export '+i+' · source rows 13\n'));
  assert.equal(text.includes('reported charges only'),b.id==='lake');
  if(b.id==='opal') {
    assert(text.includes('Prior CSV rows 13 and 14 → current row 13. Posting identities unverified.'));
    assert(text.includes('one repeated posting') && !text.includes('POST-AUG-'));
    await inspect(r,'resolved');
  }
  if(b.id==='elm' && !responsive && !selfServe) {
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
  if(preflight) assert.equal(requests.filter(([method,path])=>method==='POST' && path==='/preview/').length,1);
  return {id:b.id,eligible:true,hold,heldAt,elapsed,matched:true,preparation,assisted:help.length>0,help,brief,check};
}

(async()=>{
  const browser = await chromium.launch();
  try {
    for(const b of panel) {
      const p = await login(browser,b,'owner');
      assert.equal(await p.locator('.drivers').count(),0);
      if(preflight && b.id==='elm') await independent.edgeChecks(p);
      if(selfServe && !preflight && b.id==='elm') {
        await inspect(p,'welcome');
        await p.locator('a[href="#file"]').press('Enter');
        assert.equal(await p.evaluate(()=>document.activeElement.id),'file');
        await p.locator('a[href="/practice/"]').press('Enter');
        await p.locator('.solution summary').press('Enter');
        await inspect(p,'practice');
        await p.click('a[href="/#upload"]');
        assert.equal(await p.locator('#history,.drivers,.recent').count(),0);
      }
      await submit(p,b.first);
      await save(p);
      await close(p);
      const r = await login(browser,b,'reviewer');
      assert.equal(await r.innerText('.drivers tfoot td'),money(b.before));
      if(!selfServe && b.provider) await trace(r,b,[b.row1]);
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
    const targetCounts={
      frozen:[5,4,3,2,1,2,3], responsive:[5,4,4,2,1,3,3],
      owner:[5,4,4,4,1,3,3], preflight:[5,4,4,4,4,0,0]
    };
    assert.deepEqual(counts,targetCounts[protocol]);
    if(preflight) {
      assert.deepEqual(results.map(row=>row.preparation.signal),['checked','total','gap','repeat','scope']);
      assert.equal(eligible.filter(row=>row.preparation.regenerated).length,3);
    }
    const median = (times[Math.floor((times.length-1)/2)]+times[Math.floor(times.length/2)])/2;
    const report = {synthetic:true, protocol, medianAutomationMs:median, unassisted:counts[3],
      firstAttemptTargetMet:counts[4]*100>=80*eligible.length,
      unchangedFirstPass:good.filter(row=>!row.hold&&!row.preparation?.regenerated).length,
      firstPass:counts[4], recovered:counts[5], correctable:counts[6], eligible:eligible.length,
      unassistedTargetMet:counts[3]*100>=80*eligible.length, correct:good.length, targetMet:good.length*100>=80*eligible.length,
      results:results.map(({brief,check,...facts})=>facts)};
    console.log(JSON.stringify(report));
    const filename=protocol==='frozen'?'scores':protocol;
    if(out) fs.writeFileSync(out+'/'+filename+'.json',JSON.stringify(report,null,2));
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
