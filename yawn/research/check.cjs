// Offline founder rehearsal. Use only disposable fictional records.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const [file='reports/founder.html',engine='chromium',out]=process.argv.slice(2);
(async()=>{
 const b=await require('playwright')[engine].launch();
 try{
  const p=await b.newPage({reducedMotion:'reduce'});
  p.setDefaultTimeout(4500);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
  await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  const tab=v=>p.locator('[data-view='+v+']').press('Enter');
  const body=()=>p.innerText('main');
  const fits=async label=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),label);
  const confirm=()=>p.click('#proceed');
  await p.goto(require('node:url').pathToFileURL(path.resolve(file)).href);
  console.log(engine,'navigation ms with axe',await p.evaluate(()=>performance.getEntriesByType('navigation')[0].duration));
  for(const width of [320,390,768,1280,1440,1920]){
   await p.setViewportSize({width,height:width<768?844:960});
   for(const view of ['start','session','trial','practice','pairs','evidence','value','library']){
    await tab(view);
    await p.evaluate(()=>document.fonts.ready);
    await fits(view+width);
    if([390,1440].includes(width)){
     if(out)await p.screenshot({path:path.join(out,'desk'+view+width+'.png')});
     const faults=await p.evaluate(async()=> (await axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']})).violations.map(v=>[v.id,v.nodes.slice(0,2).map(n=>n.target)]));
     assert.deepEqual(faults,[],view+width+JSON.stringify(faults));
    }
   }
  }
  await p.setViewportSize({width:390,height:840});
  await p.emulateMedia({forcedColors:'active'});
  await p.evaluate(()=>document.documentElement.style.fontSize='150%');
  for(let i=0;i<17;i++){
   await p.selectOption('#topic',String(i));
   await fits('topic '+i);
  }
  await p.evaluate(()=>{document.documentElement.style.fontSize='';document.body.style.zoom='2'});
  await p.setViewportSize({width:1280,height:900});
  for(const v of ['start','session','trial','practice','pairs','evidence','value','library']){await tab(v);await fits(v)}
  await p.evaluate(()=>document.body.style.zoom='');
  await tab('value');
  const before=await p.innerText('#model');
  await p.selectOption('#preset','2');
  assert.notEqual(await p.innerText('#model'),before);
  await tab('start');
  await p.click('[data-action=seed]');await confirm();
  assert.equal((await body()).match(/Revise/g)?.length,2);
  await tab('trial');await p.fill('#m0','46');await p.selectOption('#rating','1');
  await p.click('[data-action=tick]');await p.click('[data-action=zero]');
  const dl=p.waitForEvent('download');await p.click('#export');
  const buffer=fs.readFileSync(await (await dl).path());
  const doc=JSON.parse(buffer);
  assert.equal(doc.records.length,10);
  const upload=buf=>p.setInputFiles('#file',{name:'cohort.json',mimeType:'application/json',buffer:buf});
  await p.click('#erase');await p.click('#cancel');
  assert.equal(await p.inputValue('#m0'),'46');
  await p.click('#erase');await confirm();
  assert.match(await body(),/0 of 10/);
  await upload(buffer);await confirm();
  await tab('trial');assert.equal(await p.inputValue('#m0'),'46');
  doc.records[1].slot=0;
  await upload(Buffer.from(JSON.stringify(doc)));
  await p.getByText(/File rejected/).waitFor();
  assert.equal(await p.inputValue('#m0'),'46');
  await tab('session');await p.selectOption('#phase','7');await confirm();
  assert(await p.isDisabled('#phase'));
  await p.click('#clear');await confirm();
  assert.equal(await p.inputValue('#phase'),'0');
  const action=name=>p.click('[data-action='+name+']');
  await tab('practice');
  await action('measure');
  await action('measure');
  await p.click('#export');
  assert.match(await p.innerText('#status'),/Stop the practice clock/);
  await action('measure');await action('finish');
  assert.notEqual(await p.inputValue('#s0'),'');
  await p.fill('#s0','70');await p.fill('#s1','65');
  assert.match(await p.innerText('#timing'),/Invalid/);
  await p.fill('#s1','100');await p.selectOption('#attempt','1');
  await action('advance');
  assert.equal(await p.inputValue('#round'),'1');
  await action('measure');await tab('pairs');await tab('practice');
  assert.equal(await p.inputValue('#attempt'),'7');
  await p.selectOption('#round','0');assert.equal(await p.inputValue('#s0'),'70');
  await tab('pairs');await action('timedExamples');await confirm();
  assert.match(await body(),/7 \/ 8/);
  assert.match(await body(),/Incorrect/);
  assert.match(await body(),/−180 s|-180 s/);
  assert.match(await body(),/below 1,200 seconds/);
  assert.match(await body(),/lower completion/);
  await tab('practice');await p.selectOption('#round','2');
  await p.fill('#s1','1600');await p.fill('#s0','1510');
  await tab('pairs');assert.match(await body(),/Over time/);
  assert.match(await body(),/6 \/ 8/);
  const overDownload=p.waitForEvent('download');await p.click('#export');
  await upload(fs.readFileSync(await (await overDownload).path()));await confirm();
  await tab('pairs');assert.match(await body(),/Over time/);
  await action('timedExamples');await confirm();
  const exampleDownload=p.waitForEvent('download');await p.click('#export');
  const sample=fs.readFileSync(await (await exampleDownload).path());
  await p.click('#erase');await confirm();await upload(sample);await confirm();
  await tab('pairs');assert.match(await body(),/7 \/ 8/);
  if(out)for(const width of [390,1440]){
   await p.setViewportSize({width,height:920});await fits('seeded pairs');
   await p.screenshot({path:path.join(out,'populated'+width+'.png')});
  }
  await tab('session');await p.selectOption('#phase','7');await confirm();
  await tab('practice');assert(await p.isDisabled('#attempt'));
  await tab('pairs');assert.match(await body(),/6 \/ 8/);
  await p.reload();assert.match(await body(),/0 of 10/);
  assert.equal(await p.evaluate(()=>{try{return localStorage.length+sessionStorage.length}catch{return 0}}),0);
  assert.deepEqual(errors,[]);
  console.log(engine,'48 layouts, 16 axe scans, guide, keyboard, pricing, records and offline checks passed');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
