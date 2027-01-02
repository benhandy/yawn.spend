// Facilitator setup on a fresh --study checkout only. No external participant data.
const assert=require('node:assert/strict');
const url=process.argv[2];
assert.match(url,/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/);
const day=n=>new Date(Date.now()+86400000*n).toISOString().slice(0,10);
(async()=>{
 const b=await require('playwright').chromium.launch();
 try{
  const open=async role=>{
   const p=await b.newPage();p.setDefaultTimeout(6000);
   await p.goto(url);
   assert.match(await p.innerText('main'),/Study workspace/);
   await p.click('[value='+role+']');
   return p;
  };
  const a=await open('aster-owner');
  assert.match(await a.innerText('main'),/Saved periods · 1/);
  assert.match(await a.innerText('main'),/248,000/);
  assert.equal((await a.request.get(new URL('/demo/held.csv',url).href)).status(),403);
  const p=await open('cedar-owner');
  assert.equal((await p.request.get(new URL('/demo/current.csv',url).href)).status(),403);
  assert.equal(await p.locator('#history-watch').count(),0,'Use a new study checkout.');
  const action=async name=>{
   const response=p.waitForResponse(r=>r.request().method()==='POST'&&r.url().endsWith('/budget/'));
   await p.click('button[value="'+name+'"]');
   assert.equal((await response).status(),302,name);
  };
  async function terms(n){
   await p.fill('#id_scope','Cedar / compute');
   await p.fill('#id_limit','180000');
   await p.fill('#id_start',day(n));await p.fill('#id_end',day(n+29));
   await p.check('#id_agree');await action('save');
  }
  await terms(-44);
  const rows=Array.from({length:30},(_,i)=>day(i-44)+',Cedar / compute,USD,5400');
  const form=p.locator('form:has([name=daily])');
  if(!await form.isVisible())await p.getByText('Import daily usage',{exact:true}).click();
  await form.locator('[name=daily]').setInputFiles({name:'cedar-1.csv',mimeType:'text/csv',
   buffer:Buffer.from('date,scope,unit,amount\n'+rows.join('\n')+'\n')});
  await form.locator('[name=complete]').check();await action('import');
  await p.locator('#decision-form > summary').press('Enter');
  await p.selectOption('#decision-stage','investigate');
  const note='Check the batch contract at the next review.';
  await p.fill('#note',note);await action('note');
  await p.getByText('End this cycle',{exact:true}).click();
  await p.check('[name=confirm]');await action('archive');
  await terms(-14);
  const check=await open('cedar-reviewer');
  const text=await check.innerText('main');
  assert(text.includes(note)&&text.includes('162,000')&&text.includes(day(-14)));
  assert.equal(await check.locator('[name=daily]').count(),0);
  console.log('Prior-only Aster and Cedar, reviewer, restricted practice links and UTC cutoff verified',day(0));
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
