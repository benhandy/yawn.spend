// Disposable Cedar only. This writes fictional bills, never an existing business.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const [base,out] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/.test(base));
(async()=>{
 const b=await require('playwright').chromium.launch();
 try {
  const p=await b.newPage({reducedMotion:'reduce'});
  await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  p.setDefaultTimeout(8000);
  const go = path=>p.goto(new URL(path,base).href);
  const press = selector=>p.locator(selector).press('Enter');
  const act = name=>press('button[value="'+name+'"]');
  const text = ()=>p.innerText('main');
  async function inspect(name){
   await p.waitForLoadState();
   for(const width of [320,390,768,1280,1440,1920]){
    await p.setViewportSize({width,height:width<500?844:960});
    await p.evaluate(()=>document.fonts.ready);
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' '+width);
    if(![390,1440].includes(width))continue;
    if(out)await p.screenshot({path:out+'/'+name+width+'.png',fullPage:true});
    const issues=await p.evaluate(async()=>(await axe.run(document,{
     runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
    })).violations.map(v=>[v.id,v.nodes[0].target]));
    assert.deepEqual(issues,[]);
   }
   console.log(name,'six widths and two axe scans passed');
  }
  const full='/budget/full/';
  const source=name=>__dirname+'/../evaluation/full96/example/'+name+'.csv';
  const owner=async()=>{await go('/demo/');await act('cedar-owner');await p.waitForURL('**/budget/');};
  const logout=async()=>{await press('form[action="/logout/"] button');await p.waitForURL('**/demo/')};
  const open=async name=>{
   await go(full);
   if(!await p.isVisible('#upload'))await p.getByText('Review another file',{exact:false}).press('Enter');
   await p.setInputFiles('#upload input[type=file]',source(name));
   await act('preview');await p.waitForSelector('[value=save]');
   assert.equal(await p.locator('#again').isVisible(),false);
  };
  const save=async action=>{
   if(await p.isVisible('[name=corrected]'))await p.check('[name=corrected]');
   await p.locator('[name=confirm]').press('Space');
   await act(action);await p.waitForSelector('button[value=export]');
  };
  const attach=async(name,path)=>{
   await p.getByText('Check against invoice',{exact:true}).press('Enter');
   await p.setInputFiles('form:has(button[value=invoice]) input[type=file]',__dirname+'/../evaluation/'+path);
   await act('invoice');await p.waitForSelector('[value=match]');
   assert.match(await text(),/0 USD difference/);
   await save('match');
   await inspect(name);
  };
  p.on('pageerror',e=>console.log(e.message));
  if(!process.env.FULL_RESTART){
   await owner();await press('a[href="/budget/full/"]');await inspect('start');
   const demo = await p.request.get(new URL('/demo/invoice/azure-full.csv',base).href);
   assert.deepEqual(await demo.body(),fs.readFileSync(source('azure-full')));
   await p.setInputFiles('#upload input[type=file]',{name:'bad.csv',mimeType:'text/csv',
    buffer:Buffer.from(fs.readFileSync(source('azure-full'),'utf8').replace('USD','EUR'))});
   await act('preview');await p.waitForSelector('[role=alert]');await inspect('held');
   await open('azure-full');assert.match(await text(),/180,000/);await inspect('preview');await save('save');
   await attach('azure','multi95/example/azure.json');
   const ready=p.waitForEvent('download');await act('export');
   const brief=fs.readFileSync(await (await ready).path(),'utf8');
   assert.match(brief,/Pretax less report 0/);
   if(out)fs.writeFileSync(out+'/brief.txt',brief);
   await p.locator('dd a').first().press('Enter');
   await p.waitForSelector('#row-2');assert.match(await text(),/Row 91/);
   await inspect('trace');
   await open('aws-full');await save('save');await attach('aws','invoice94/example/invoice.json');
   await logout();await owner();await open('may');await save('save');
   assert.match(await text(),/6,500 USD/);await inspect('may');
   await open('corrected');await inspect('correct');await save('save');await go(full);
   assert.match(await text(),/6,400 USD/);await logout();
  }else await go('/demo/');
  await act('cedar-reviewer');await p.waitForURL('**/budget/');await go(full);
  assert.equal(await p.locator('input[type=file]').count(),0);assert.match(await text(),/6,400 USD/);
  await inspect('reader');await logout();await act('birch-owner');await go(full);
  assert.doesNotMatch(await text(),/SUB-16|6,400 USD/);await logout();
  if(process.env.FULL_RESTART){
   await owner();await go('/delete/');await p.check('[name=confirm]');await p.click('button.primary');
   await go(full);assert.doesNotMatch(await text(),/Review history|SUB-16/);await inspect('erased');
  }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
