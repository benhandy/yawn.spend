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
  const start=performance.now()
  const mode=process.env.INVOICE_MODE;
  const invoice='/budget/invoice/';
  const upload=async(name,file)=>{await p.setInputFiles('[name='+name+']',file);await press('main button.primary')};
  const path=name=>__dirname+'/../evaluation/invoice94/example/'+name
  const json=path('invoice.json')
  await go('/demo/');
  if(mode!=='reader'){
   await act('cedar-owner');await p.waitForURL('**/budget/');
   if(mode!=='issued'){
    await press('a[href="/budget/invoice/"]');await inspect('start');
    for(const name of ['cost.csv','invoice.json']){
     const file=await p.request.get(new URL('/demo/invoice/'+name,base).href)
     assert.deepEqual(await file.body(),fs.readFileSync(path(name)))
    }
    const pdf=await b.newPage()
    await pdf.setContent('<p>Subtotal USD 242,400.00</p><div style="break-before:page"><p>Total tax USD 19,392.00</p><p>Invoice total USD 261,792.00</p></div>')
    await upload('invoice',{name:'example.pdf',mimeType:'application/pdf',buffer:await pdf.pdf()})
    await pdf.close()
    await p.getByText(/Page 2 .*Invoice total/).first().waitFor()
    assert.equal(await p.locator('[name=confirm]').count(),0)
    await inspect('pdf')
    const bad=fs.readFileSync(json,'utf8').replace('261792.00','261790.00')
    await upload('invoice',{name:'held.json',mimeType:'application/json',buffer:Buffer.from(bad)})
    await p.getByRole('alert').waitFor();await inspect('hold')
    await upload('invoice',json);await p.waitForSelector('[name=confirm]');await inspect('invoice');
    await p.locator('[name=confirm]').press('Space');await act('save');
    await p.waitForSelector('a[href="/budget/native/"]')
   }
   await go('/budget/native/');await upload('cost',path('cost.csv'));
   await p.waitForSelector('[name=complete]');
   if(mode!=='issued')await p.fill('[name=limit]','250000')
   await p.check('[name=complete]');await press('main button.primary')
   await p.waitForSelector('a[href="/budget/close/"]')
   await press('a[href="/budget/invoice/"]')
   if(mode==='issued')await upload('invoice',json)
   await p.waitForSelector('button[value=save]');await inspect('match');
   await p.check('[name=confirm]');await act('save');await p.waitForSelector('[value=export]')
   await inspect('saved')
   const download=p.waitForEvent('download');await act('export');
   const brief=fs.readFileSync(await (await download).path(),'utf8')
   assert.match(brief,/USD \+2400/);assert.match(brief,/TotalAmount 261792/);
   if(mode==='issued')assert.match(brief,/First forecast/)
   if(out)fs.writeFileSync(out+'/brief.txt',brief);
   await require("./provider_check.cjs")(p,inspect,out,false)
   await press('form[action="/logout/"] button');await p.waitForURL('**/demo/')
  }
  await act('cedar-reviewer');await p.waitForURL('**/budget/');await go(invoice);
  assert.equal(await p.locator('input[type=file]').count(),0)
  assert.match(await text(),/\+2,400 USD/);await inspect('reader')
  await require("./provider_check.cjs")(p,inspect,out,true)
  console.log(Math.round(performance.now()-start))
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
