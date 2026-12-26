// Disposable fresh demo only. These are machine timings, never participant observations.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const [base, out, engine='chromium'] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/.test(base));
const budget = new URL('/budget/',base).href;
(async()=>{
 const browser = await require('playwright')[engine].launch();
 const p = await browser.newPage({reducedMotion:'reduce'});
 p.setDefaultTimeout(7000);
 await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
 const text = ()=>p.innerText('main');
 const act = async value=>{
   await p.locator('button[value="'+value+'"]').press('Enter');
   await p.waitForLoadState();
 };
 // Acknowledgement and consecutive notes redirect to the same URL. Observe
 // each actual POST and its replacement document before touching the next form.
 async function update(value, expected={}) {
   const [response] = await Promise.all([
     p.waitForResponse(r => r.url() === budget && r.request().method() === 'POST'),
     p.waitForEvent('domcontentloaded'),
     p.locator('button[value="'+value+'"]').click()
   ]);
   const fields = new URLSearchParams(response.request().postData());
   for (const [key, wanted] of Object.entries({action:value,...expected}))
     assert.equal(fields.get(key),wanted);
   assert.equal(response.status(),302);
   assert.equal(p.url().split('#')[0],budget);
 }
 const start = performance.now();
 async function inspect(name) {
   console.log(engine,name,Math.round(performance.now()-start),'ms elapsed including prior inspections');
   for (const width of [320,390,768,1280,1920,1440]) {
     await p.setViewportSize({width,height:width<500?844:960});
     // Align the review after reflow, not before changing from desktop to phone.
     // Otherwise scroll anchoring can move the document while axe samples targets.
     const small = await p.evaluate(async stage=>{
       const frame = ()=>new Promise(resolve=>requestAnimationFrame(resolve));
       await document.fonts.ready;
       await frame();
       if(stage==='plan') document.getElementById('decision').scrollIntoView({behavior:'instant'});
       else window.scrollTo({top:0,behavior:'instant'});
       await frame();
       await frame();
       const targets=document.querySelectorAll('header nav a, header nav button, .monitor summary, .monitor button, .facts a, .tools a');
       return [...targets].filter(node=>node.getClientRects().length).flatMap(node=>{
         const {width,height}=node.getBoundingClientRect();
         return width<24 || height<24 ? [[node.textContent.trim(),width,height]] : [];
       });
     },name);
     assert.deepEqual(small,[],name+' '+width+' undersized targets '+JSON.stringify(small));
     assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' '+width);
     if (![390,1440].includes(width)) continue;
     if(out) await p.screenshot({path:out+'/'+name+width+'.png'});
     const violations = await p.evaluate(async()=> (await axe.run(document,{
       runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
     })).violations.map(v=>[v.id,v.nodes.map(n=>[n.target,n.failureSummary])]));
     assert.deepEqual(violations,[],name+' '+width+' '+JSON.stringify(violations));
   }
 }
 async function terms(){
   await p.check('#id_agree');
   await act('save');
   await p.locator('#practice').waitFor();
 }
 async function upload(stage, expected){
   const file = p.waitForEvent('download');
   await p.click('a[href="/demo/'+stage+'.csv"]');
   const downloaded = await file;
   const form = p.locator('form[enctype="multipart/form-data"]');
   if(!await form.isVisible()) await p.getByText('Import daily usage',{exact:true}).click();
   await form.locator('input[type=file]').setInputFiles({
      name:downloaded.suggestedFilename(),mimeType:'text/csv',buffer:fs.readFileSync(await downloaded.path())
   });
   await form.locator('[name=complete]').check();
   const t = performance.now();
   await act('import');
   await p.getByText(expected).first().waitFor();
   console.log('acceptance',stage,Math.round(performance.now()-t),'ms');
 }
 async function logout(){
   await p.click('form[action="/logout/"] button');
   await p.waitForURL(base);
 }
 try {
   await p.goto(base);
   await act('cedar-owner');
   await p.waitForURL(budget);
   if(process.env.CEDAR_RESTART==='delete'){
     assert.match(await text(),/Planned action · Defer optional batches/);
     assert.match(await text(),/35,500 over/);
     // A later correction belongs to the same day. No extra day's spend.
     const csv=await (await p.request.get(new URL('current.csv',base).href)).text();
     const replacement=csv.replace(/,8000\n$/,',9400\n');
     assert.notEqual(replacement,csv);
     await p.getByText('Import daily usage',{exact:true}).click();
     const form=p.locator('form[enctype="multipart/form-data"]');
     await form.locator('[name=daily]').setInputFiles({
       name:'revised.csv',mimeType:'text/csv',buffer:Buffer.from(replacement)
     });
     await form.locator('[name=complete]').check();
     await form.locator('[name=corrected]').check();
     await act('import');
     const change=p.locator('.checkpoint');
     await change.getByText('Recorded spend rose $1,400.').waitFor();
     assert.match(await change.innerText(),/1 revised day · 0 new/);
     assert.match(await change.innerText(),/Estimated close.*215,500/);
     assert.match(await change.innerText(),/forecast method changed/);
     assert.match(await change.innerText(),/Estimated close.*\(.+?\) → .+?\(.+?\)/);
     assert(await change.locator('#decision-form > summary').isVisible());
     const alternative = p.locator('.forecast-basis a');
     assert.match(await p.innerText('h1'), /Both estimates exceed budget/);
     assert.match(await alternative.innerText(), /Trend\s+\$102,376\.92 over\s+Recent 7-day average\s+\$40,100 over/i);
     await alternative.press('Enter');
     await p.waitForSelector('#calculation:focus');
     assert.match(await p.innerText('#calculation'), /Estimated close.*Trend/s);
     assert.match(await p.innerText('#calculation'), /Recent pace · \$220,100/);
     await p.locator('[href="#past-errors"]').press('Enter');
     await p.waitForSelector('#past-errors:focus');
     await p.locator('#past-errors + .return-summary').press('Enter');
     await p.waitForSelector('#calculation:focus');
     await p.locator('#calculation + .return-summary').press('Enter');
     await p.waitForSelector('#budget-summary:focus');
     await inspect('return-correction');
     const earlier = p.locator('.prior a').first();
     const anchor = await earlier.getAttribute('href');
     assert.match(anchor, /^#revision-\d+$/);
     await earlier.press('Enter');
     await p.waitForSelector(anchor + ':focus');
     assert.match(await p.innerText(anchor), /162,000/);
     await p.locator(anchor + ' .return-summary').press('Enter');
     await p.waitForSelector('#budget-summary:focus');
     await change.getByText('Check changes').press('Enter');
     await p.locator('#comparison').waitFor();
     assert.match(await p.innerText('#comparison'),/87,500 → .88,900/);
     assert.match(await p.innerText('.day-changes'),/8000\s+9400/);
     await p.locator('a[href="#corrected"]').press('Enter');
     await p.locator('#corrected').waitFor();
     assert.match(await p.innerText('#corrected'),/8000\s+9400/);
     await p.goto(new URL('/delete/',base).href);
     await p.check('[name=confirm]');
     await p.click('button.primary');
     await p.goto(budget);
     assert.doesNotMatch(await p.textContent('main'),/Defer optional batches|35,500|162,000/);
     assert.equal(await p.locator('#history-watch').count(),0);
     console.log('Restart and billing deletion passed');
     return;
   }
   assert.match(await text(),/Two cycles to try/);
   await inspect('practice');
   await terms();
   await upload('close',/162,000 recorded/);
   await p.locator('#decision-form > summary').press('Enter');
   await p.selectOption('#decision-stage','investigate');
   await p.fill('#note','Recheck the batch contract at the next close');
   await update('note',{decision:'investigate',note:'Recheck the batch contract at the next close'});
   await inspect('close');
   const brief = p.waitForEvent('download');
   await act('export');
   assert.match(fs.readFileSync(await (await brief).path(),'utf8'),/162,000/);
   await p.getByText('End this cycle',{exact:true}).click();
   await p.check('[name=confirm]');
   await act('archive');
   await terms();
   await upload('delayed',/2 closed days are missing/);
   assert.doesNotMatch(await text(),/Estimated close/);
   await inspect('delayed');
   await upload('current',/35,500 over/);
   assert.match(await text(),/Review now/);
   assert.match(await text(),/Practice complete/);
   assert.equal(await p.locator('[href="/demo/delayed.csv"]').count(),0);
   assert.match(await text(),/18,000 left/);
   assert.match(await p.innerText('#decision'),/Recheck the batch contract/);
   await p.getByText('Reopen previous close',{exact:false}).click();
   assert.match(await p.locator('details[open] > .revision:target:focus').innerText(),/162,000/);
   await p.evaluate(()=>window.scrollTo(0,0));
   await inspect('fresh');
   for(const [selector, target] of [['.facts a[href="#daily"]','#daily'],
     ['.facts a[href="#balance"]','#balance'],['.facts a[href="#calculation"]','#calculation'],
     ['a[href="#coverage"]','#coverage']]){
     await p.goto(budget);
     await p.locator(selector).press('Enter');
     await p.locator(target).waitFor();
     assert(await p.isVisible('[value=ack]'));
   }
   await p.goto(budget);
   await update('ack');
   for(const [stage,note] of [['investigate','Check batch pricing'],['plan','Defer optional batches']]){
     await p.locator('#decision-form > summary').press('Enter');
     await p.selectOption('#decision-stage',stage);
     await p.fill('#note',note);
     const followup=new Date().toISOString().slice(0,10);
     await p.fill('[name=followup]',followup);
     await update('note',{decision:stage,note,followup});
     // Wait for the persisted decision, never the previous document or editable value.
     await p.locator('#decision p').filter({hasText:note}).first().waitFor();
     assert((await text()).includes(note));
   }
   await inspect('plan');
   await logout();
   await act('cedar-reviewer');
   await p.waitForURL(budget);
   assert.match(await text(),/Planned action · Defer optional batches/);
   assert.match(await p.innerText('.checkpoint'),/Follow-up due/);
   assert.equal(await p.locator('[value=note],[value=import],[value=save]').count(),0);
   assert.equal((await p.request.get(new URL('current.csv',base).href)).status(),403);
   await logout();
   await act('birch-owner');
   await p.goto(budget);
   assert.doesNotMatch(await p.textContent('main'),/Cedar|Defer optional batches/);
   assert.equal((await p.request.get(new URL('current.csv',base).href)).status(),403);
   console.log('Two-cycle practice passed');
 } catch(error){console.error((await text()).slice(0,420));throw error}
 finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
