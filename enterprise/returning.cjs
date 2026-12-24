// Two isolated fictional businesses. No directory calls, payments or external messages.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
const {base,out,login,close,inspect,submit,save} = require('./panel.cjs');
const summit={id:'summit',name:'Summit Studio'}, forest={id:'forest',name:'Forest Design'};
const metrics={synthetic:true};
const now=()=>Math.round(performance.now());
const checkResult=p=>p.waitForSelector('#import-result',{timeout:30000});
async function feed(p,total) {
  await p.goto(base+'pilot/');
  await p.check('[name=consent]');
  const start=now();
  await p.locator('form[action="/pilot/refresh/"] button').press('Enter');
  await checkResult(p);
  assert((await p.innerText('h1')).includes(total));
  const elapsed=now()-start;
  await save(p);
  return elapsed;
}
async function zoom(p) {
  await p.setViewportSize({width:640,height:460});
  // Reflow under double text size, then emulate a 2x CSS zoom at laptop width.
  for(const [width,property,value] of [[640,'fontSize','200%'],[1280,'zoom','2']]) {
    await p.setViewportSize({width,height:900});
    await p.evaluate(([key,val])=>document.body.style[key]=val,[property,value]);
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),property);
    await p.evaluate(key=>document.body.style[key]='',property);
  }
}
async function launch(browser){
  let p=await login(browser,summit,'owner');
  await p.click('a[href="/pilot/"]');
  await p.selectOption('[name=plan]','fixture');
  await p.click('[value=start]');
  await inspect(p,'programme');
  metrics.firstPreviewMs=await feed(p,'60.00');
  await close(p);
  p=await login(browser,summit,'owner');
  const r=await login(browser,summit,'reviewer');
  assert.equal(await r.innerText('.drivers tfoot td'),'60.00');
  const start=now();
  await feed(p,'72.00');
  await r.reload();
  const brief=new URL(await r.getAttribute('a[href^="/brief/"]','href'),base).href;
  await r.click('a[href^="/check/"]');
  await r.selectOption('[name=provider]','Cedar');
  for(const [name,value] of Object.entries({amount:'12',earlier:'3',later:'3'}))
    await r.fill('[name='+name+']',value);
  await r.locator('button.primary').press('Enter');
  assert.equal(await r.innerText('h1'),'Figures match.');
  metrics.returnThroughMatchMs=now()-start;
  await p.click('a[href^="/investigate/"]');
  const url=p.url();
  await p.selectOption('[name=provider]','Cedar');
  await p.fill('[name=limit]','65');
  await inspect(p,'plan');
  await p.click('#investigation button');
  await p.goto(base+'pilot/');
  await p.check('[name=confirmed]');
  await p.click('[value=review]');
  await inspect(p,'decision');
  await p.fill('[name=price]','0.000000000001');
  const [download]=await Promise.all([p.waitForEvent('download'),p.click('[value=draft]')]);
  const draft=fs.readFileSync(await download.path(),'utf8');
  assert(draft.includes('NO PAYMENT DUE') && draft.includes('USD 0.000000000002'));
  await p.selectOption('[name=plan]','fixture');
  await p.click('[value=renew]');
  metrics.thirdPreviewMs=await feed(p,'67.00');
  await inspect(p,'workspace');
  for (const visitor of [r,p]) {
    await visitor.goto(base);
    const resume=visitor.locator('.resume');
    assert.match(await resume.innerText(),/Cedar[\s\S]*32.00 → 26.00[\s\S]*Above threshold/);
    await resume.locator('a[href^="/investigate/"]').press('Enter');
    await visitor.waitForURL(url);
  }
  assert.equal(await r.locator('#outcome').count(),0);
  assert.match(await p.innerText('main'),/Above threshold/);
  assert.match(await p.innerText('main'),/-6.00/);
  assert.equal(await p.inputValue('#outcome [name=revision]'),'');
  await p.selectOption('#outcome [name=revision]',{index:1});
  await p.selectOption('[name=outcome]','reviewed');
  await p.click('#outcome button');
  await r.goto(base);
  assert.equal(await r.locator('.resume').count(),0);
  await r.getByText('View outcome',{exact:false}).click();
  await r.waitForURL(url);
  assert.match(await r.innerText('main'),/Source records reviewed/);
  assert.equal(await r.locator('#outcome').count(),0);
  await inspect(r,'outcome');
  await zoom(r);
  await p.goto(base);
  await submit(p,'longer.csv','returning');
  await p.click('a[href$="/duration/"]');
  await p.check('[name=scope]');
  await p.click('button.primary');
  assert.match(await p.innerText('main'),/lower/);
  assert.match(await p.innerText('main'),/22.333333/);
  assert.equal((await r.request.get(p.url())).status(),403);
  await inspect(p,'duration');
  await p.goto(base+'team/');
  await p.click('a[href="/governance/"]');
  await p.click('#reviews [value=block]');
  assert.equal((await r.request.get(brief)).status(),403);
  await r.goto(base);
  assert.equal(await r.locator('a[href^="/brief/"]').count(),0);
  await p.selectOption('#retention select','30');
  await p.click('#retention button');
  await inspect(p,'permissions');
  await zoom(p);
  const portable=new URL(await p.getAttribute('#portability','href'),base).href;
  const data=await (await p.request.get(portable)).json();
  assert.equal(data.periods.length,3);
  assert.equal(data.periods[1].followup.outcome,'reviewed');
  assert.equal((await r.request.get(portable)).status(),403);
  await p.click('#reviews [value=allow]');
  assert.equal((await r.request.get(brief)).status(),200);
  await r.goto(base+'choose/');
  await r.click('a[href="/closure/"]');
  await inspect(r,'closure');
  await r.fill('#closure [name=password]',require('../private/enterprise/credentials.json')['reviewer@summit.test']);
  await r.check('#closure [name=confirm]');
  await r.click('#closure button');
  assert.equal((await r.request.get(brief,{maxRedirects:0})).status(),302);
  await r.context().close();
  await p.goto(base+'pilot/');
  await p.click('[value=cancel]');
  await p.goto(base+'delete/');
  await p.check('[name=confirm]');
  await p.click('button.primary');
  for(const link of [url,portable])assert.equal((await p.request.get(link)).status(),409);
  await close(p);
  console.log('Summit · three periods, handoff, observation, held rates, governance, closure and deletion passed');
}
async function groups(browser){
  const p=await login(browser,forest,'owner');
  await submit(p,'baseline.csv','groups');await save(p);
  await submit(p,'ambiguous.csv','groups');
  const original=p.url();
  await inspect(p,'groups');
  for(const file of ['wrong','corrected']){
    for(const [i,n] of ['1','2','2'].entries())await p.locator('#repair select').nth(i).selectOption(n);
    await p.setInputFiles('#repair [name=file]','evaluation/groups/'+file+'.csv');
    await p.check('[name=confirmed]');
    await p.click('#repair button');
    await checkResult(p);
    if(file==='wrong'){
      assert.match(await p.innerText('[role=alert]'),/differs/);
      await p.click('a[href^="/imports/"]');
      assert.equal(p.url(),original);
    }
  }
  await save(p);
  const r=await login(browser,forest,'reviewer');
  assert.equal(await r.innerText('.drivers tfoot td:last-child'),'+6.00');
  const brief=new URL(await r.getAttribute('a[href^="/brief/"]','href'),base).href;
  const text=await (await r.request.get(brief)).text();
  assert(text.includes('Prior CSV rows 2, 3, 4 → current row 4') && text.includes('Posting identities unverified.'));
  await r.locator('#evidence summary').last().click();
  await inspect(r,'citations');
  await close(r);await close(p);
  console.log('Forest · three posting groups, equal-total error, correction and brief passed');
}
(async()=>{
  const browser=await chromium.launch();
  try{
    await launch(browser);
    await groups(browser);
    if(out)fs.writeFileSync(out+'/timing.json',JSON.stringify(metrics,null,2));
    console.log(JSON.stringify(metrics));
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
