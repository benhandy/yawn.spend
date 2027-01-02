// Disposable Cedar only. This writes fictional bills, never an existing business.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const [base,out] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/.test(base));
const native = !!process.env.NATIVE_COST;
const file = name => __dirname+'/../evaluation/'+(native?'native93':'close92')+'/example/'+name+'.csv';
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
  async function reader(){
   await go('/demo/');
   await act('cedar-reviewer');
   await go('/budget/close/');
   assert.match(await text(),/\+2,400 unexplained/);
   assert.equal(await p.locator('[value=bind]').count(),0);
   await p.getByText(native?/Statement · B1/:/Statement · S123/).press('Enter');
   assert.match(await text(),native?/AWS · USD 10400/:/Pine · USD 47400/);
   await inspect('reviewer');
  }
  if(process.env.CLOSE_RESTART)return await reader();
  await go('/demo/');
  await act('cedar-owner');
  if(native){
   await press('a[href="/budget/native/"]');
   await inspect('start');
   for(const name of ['cur','statement']){
    const response=await p.request.get(new URL('/demo/cost/'+name+'.csv',base).href);
    assert.deepEqual(await response.body(),fs.readFileSync(file(name)));
   }
   await p.setInputFiles('[name=cost]',file('statement'));
   await press('main button.primary');
   await p.getByRole('alert').waitFor();
   await inspect('hold');
   await p.setInputFiles('[name=cost]',file('cur'));
   await press('main button.primary');
   await p.waitForSelector('[name=limit]');
   await inspect('preview');
   await p.fill('[name=limit]','250000');
   await p.locator('[name=complete]').press('Space');
   await press('main button.primary');
  }else{
   await p.fill('#id_start','2025-04-01');
   await p.fill('#id_end','2025-04-04');
   await p.check('#id_agree');
   await act('save');
   await p.setInputFiles('[name=daily]',file('daily'));
   await p.check('form[enctype] [name=complete]');
   await act('import');
  }
  await p.waitForSelector('a[href="/budget/close/"]');
  await inspect('closed');
  await press('a[href="/budget/close/"]');
  assert.match(await text(),/Save a statement/);
  await go('/#upload');
  await p.setInputFiles('#file',file(native?'statement':'charges'));
  await p.locator('#precheck .note').waitFor();
  await press('#upload button');
  await p.waitForSelector('#import-result',{timeout:30000});
  await p.check('[name=scope]');
  await press('form[action="/save/"] button.primary');
  await go('/budget/close/');
  await inspect('select');
  if(native){
   assert.equal(await p.locator('[data-kind]').count(),0);
   await p.locator('[name=confirm]').press('Space');
   await act('bind');
  }else{
   const meter=fs.readFileSync(file('meter-source'),'utf8');
   async function submit(invalid){
    await p.selectOption('[name=bill]',{index:1});
    if(invalid)await p.fill('#usage',meter.replaceAll('Cedar','Other'));
    else await p.setInputFiles('[data-kind=usage]',file('meter-source'));
    await p.setInputFiles('[data-kind=statement]',file('bill-source'));
    await p.waitForFunction(()=>['usage','statement'].every(k=>document.getElementById(k).value.length>0));
    await p.locator('[name=confirm]').press('Space');
    await act('bind');
   }
   await submit(true);
   await p.getByText(/account differs/).waitFor();
   await inspect('hold');
   await submit(false);
  }
  await p.getByText(/2,400 unexplained/).waitFor();
  assert.match(await text(),native?/Usage row 25 · Statement rows 25/:/Usage row 5 · Statement rows 5/);
  await inspect('variance');
  const result=p.waitForEvent('download');
  await act('export');
  const report=fs.readFileSync(await (await result).path(),'utf8');
  assert.match(report,/Statement minus usage · USD \+2400/);
  if(native){
   assert.match(report,/2025-04-24 · USD \+2400 · usage row 25 · statement rows 25/);
   assert.match(report,/line24/);
  }else assert.match(report,/2025-04-04 · USD \+2400 · usage row 5 · statement rows 5/);
  if(out)fs.writeFileSync(out+'/brief.txt',report);
  await press('form[action="/logout/"] button');
  await reader();
 } finally {await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
