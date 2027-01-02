// Run on a fresh, disposable team demo immediately after enterprise/validation_check.cjs.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const [url,packet,out]=process.argv.slice(2);
assert.match(url,/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/);
const expected=require('../evaluation/workbook81/controls.json').cedar;
const amount=n=>'$'+n.toLocaleString('en-US');
(async()=>{
 const b=await require('playwright').chromium.launch();
 try{
  const p=await b.newPage({reducedMotion:'reduce'});
  p.setDefaultTimeout(6000);
  await p.goto(url);
  await p.locator('[value=cedar-owner]').click();
  await p.waitForURL(new URL('/budget/',url).href);
  const body=()=>p.innerText('main');
  const capture=async label=>{
   if(!out)return;
   for(const width of [390,1440]){
    await p.setViewportSize({width,height:950});
    await p.screenshot({path:path.join(out,label+width+'.png'),fullPage:true});
   }
  };
  assert((await body()).includes(amount(expected.current.actual)));
  assert.match(await p.innerText('#decision'),/Recheck the batch contract/);
  for(const [name,accept] of [['duplicate',false],['corrected',false],['corrected',true]]){
   const f=p.locator('form:has([name=daily])');
   if(!await f.isVisible())await p.getByText('Import daily usage',{exact:true}).click();
   await f.locator('[name=daily]').setInputFiles(path.resolve(packet,'cedar-'+name+'.csv'));
   await f.locator('[name=complete]').check();
   await f.locator('[name=corrected]').setChecked(accept);
   const start=performance.now();
   const r=p.waitForResponse(r=>r.request().method()==='POST' && r.url().endsWith('/budget/'));
   await f.locator('[value=import]').click();
   assert.equal((await r).status(),accept?302:422);
   console.log(name,accept,Math.round(performance.now()-start),'ms to rendered response');
   assert((await body()).includes(amount(expected[accept?'corrected':'current'].actual)));
   if(!accept)await capture('hold-'+name);
  }
  await p.getByText('Latest correction',{exact:false}).first().click();
  const correction=p.locator('details').filter({hasText:'Latest correction'}).last();
  assert.match(await correction.innerText(),/8000\s+7000/);
  const summary='Accepted total 87,500 USD → 86,500 USD. Revised days −1,000 USD. New days (0) 0 USD. Net change −1,000 USD.';
  assert((await correction.innerText()).includes(summary));
  const shift=/Estimated close at replacement · \$215,500 .* → \$266,500 \(Trend/;
  assert.match(await correction.innerText(),shift);
  assert.doesNotMatch(await p.innerText('main'),/at the latest/);
  assert.match(await p.innerText('main'),/one-time step/);
  await capture('revised');
  const download=p.waitForEvent('download');
  await p.locator('[value=export]').click();
  const file=await download;
  const txt=fs.readFileSync(await file.path(),'utf8');
  for(const key of ['actual','remaining','paceClose','recentClose'])assert(txt.includes(amount(expected.corrected[key])),key);
  assert.match(txt,/Outlook · \$266,500 at close, \$86,500 over budget/);
  assert.match(txt,/USD exposure at recent pace · \$32,214.29/);
  assert(txt.includes(summary));
  assert.match(txt,shift);
  assert.match(txt,/8000 → 7000/);
  assert.match(txt,/Recheck the batch contract/);
  if(out)await file.saveAs(path.join(out,'cedar-brief.txt'));
  console.log('Matched duplicate, correction, previous investigation and brief passed');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
