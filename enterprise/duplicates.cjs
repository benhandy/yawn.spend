// The source ledger is an independent fictional scenario, never an app input.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
const {base,out,money,signed,login,close,inspect,submit,save} = require('./panel.cjs');
const panel = require('../evaluation/duplicates/panel.json');

async function repair(page,decision,file) {
  await page.selectOption('#repair select',decision);
  await page.setInputFiles('#repair [name=file]','evaluation/duplicates/'+file);
  await page.check('[name=confirmed]');
  await page.focus('#repair button');
  await page.keyboard.press('Enter');
  await page.waitForSelector('#import-result',{timeout:30000});
}
async function snapshot(owner) {
  await owner.goto(base+'team/');
  await owner.click('a[href="/access/"]');
  const path = await owner.getAttribute('a[href^="/access/export/"]','href');
  const response = await owner.request.get(new URL(path,base).href);
  assert.equal(response.status(),200);
  const text = await response.text();
  assert.doesNotMatch(text,/Pine|@|12\.25|P101|P201|Studio|actor/);
  return JSON.parse(text);
}
async function run(browser,b) {
  b.name = b.id[0].toUpperCase()+b.id.slice(1)+' Studio';
  const first = await login(browser,b,'owner');
  await submit(first,panel.baseline,'duplicates');
  await save(first);
  await close(first);
  const owner = await login(browser,b,'owner');
  const reader = await login(browser,b,'reviewer');
  await submit(owner,panel.held,'duplicates');
  const hold = owner.url();
  assert.match(await owner.innerText('[role=alert]'),/Rows 3 and 4 match/);
  assert.equal((await reader.request.get(hold)).status(),403);
  assert.equal(await reader.innerText('.drivers tfoot td'),money(panel.before_cents));
  if(!b.posting_ids) {
    await owner.click('main a[href="/"]');
    assert.equal(await owner.innerText('.drivers tfoot td'),money(panel.before_cents));
    assert.equal(await owner.locator('a[href^="/check/"]').count(),0);
    await close(owner); await close(reader);
    return {id:b.id,status:'held',baselinePreserved:true};
  }
  const decision = new Set(b.posting_ids).size===1?'single':'separate';
  if(decision==='single') {
    await inspect(owner,'hold');
    await repair(owner,'separate',b.replacement);
    assert.match(await owner.innerText('[role=alert]'),/differs/);
  } else {
    await repair(owner,decision,panel.conflicting_control);
    assert.match(await owner.innerText('[role=alert]'),/disagrees/);
    await inspect(owner,'conflict');
  }
  await owner.click('a[href^="/imports/"]');
  assert.equal(owner.url(),hold);
  await repair(owner,decision,b.replacement);
  assert.match(await owner.innerText('.notice'),/source decision/);
  if(decision==='separate') await inspect(owner,'verified');
  await save(owner);
  await reader.reload();
  assert.deepEqual(await reader.locator('.drivers tfoot td').allInnerTexts(),
                   [money(panel.before_cents),money(b.after_cents),signed(b.change_cents)]);
  const brief = new URL(await reader.getAttribute('a[href^="/brief/"]','href'),base).href;
  const text = await (await reader.request.get(brief)).text();
  assert(text.includes('Prior CSV rows 3 and 4 → current row 3. Posting identities unverified.'));
  assert(text.includes(decision==='single'?'one repeated posting':'two separate charges combined'));
  assert.doesNotMatch(text,/Pine|P101|P201/);
  await reader.locator('#evidence summary').last().click();
  await inspect(reader,b.id);
  await reader.click('a[href^="/check/"]');
  await reader.selectOption('[name=provider]','Pine');
  await reader.fill('[name=amount]',signed(b.change_cents));
  for(const field of ['earlier','later']) await reader.fill('[name='+field+']','3');
  await reader.click('button.primary');
  assert.equal(await reader.innerText('h1'),'Figures match.');
  const before = await snapshot(owner);
  assert.equal(before.reviewer_seats,1);
  assert.equal(before.saved_periods,2);
  assert(before.events.some(e=>e.action==='repeat.'+decision));
  if(decision==='separate') await inspect(owner,'access');
  await owner.click('main a[href="/team/"]');
  await owner.locator('details summary').first().click();
  await owner.click('[value=remove]');
  assert.equal((await reader.request.get(brief)).status(),403);
  await owner.goto(base+'delete/');
  await owner.check('[name=confirm]');
  await owner.click('button.primary');
  const after = await snapshot(owner);
  for(const k of ['reviewer_seats','pending_invitations','saved_periods','import_records'])
    assert.equal(after[k],0);
  assert.equal((await owner.request.get(brief)).status(),404);
  assert.equal((await owner.request.get(hold)).status(),409);
  assert.match(await owner.innerText('.notice'),/No reviewer seats/);
  if(decision==='separate') await inspect(owner,'exit');
  await close(owner); await reader.context().close();
  return {id:b.id,status:'matched',decision,changeUSD:signed(b.change_cents),
          failedRetryPreserved:true,accessRevoked:true,activeBillingCleared:true};
}

(async()=>{
  const browser=await chromium.launch();
  try {
    const results=[];
    for(const b of panel.cases) {
      results.push(await run(browser,b));
      console.log(b.id,'verified');
    }
    assert.deepEqual(results.map(r=>r.status),['matched','matched','held']);
    const report=JSON.stringify({synthetic:true,results},null,2);
    if(out) fs.writeFileSync(out+'/decisions.json',report);
    console.log(report);
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
