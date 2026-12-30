// Offline, synthetic, real file chooser and downloads. No application test hooks.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {pathToFileURL} = require('node:url');
const [html='reports/distribution.html',engine='chromium'] = process.argv.slice(2);
const root='evaluation/invoice94/example/';
function file(before,tax,total) {
  const value=JSON.parse(fs.readFileSync(root+'invoice.json'));
  const amounts=value.InvoiceSummaries[0].BaseCurrencyAmount;
  amounts.TotalAmountBeforeTax=amounts.AmountBreakdown.SubTotalAmount=before;
  amounts.TotalAmount=total;
  amounts.AmountBreakdown.Taxes.TotalAmount=tax;
  return {name:'same-name.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(value))};
}
const a=file('242400','19392','261792'), b=file('240600','19248','259848');
const c=file('240000','19200','259200'), invalid=file('242400','19392','261793');
async function run(browser) {
  const p=await browser.newPage({acceptDownloads:true,offline:engine!=='webkit',reducedMotion:'reduce'});
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if (/^https?:/.test(r.url())) errors.push(r.url())});
  const el=id=>p.locator('#'+id), click=id=>el(id).click();
  const idle=()=>p.locator('#work:not([inert])').waitFor();
  async function pick(id,files) {
    const [chooser]=await Promise.all([p.waitForEvent('filechooser'),click(id)]);
    await chooser.setFiles(files);
    await idle();
  }
  const attach=f=>pick('checkInvoice',f);
  const compare=p.locator('#invoice details');
  const text=()=>el('invoice').textContent();
  const report=()=>el('summary').textContent();
  async function pair(old,current) {
    const details=await compare.textContent();
    assert(details.includes('Check '+old+' '),details);
    assert(details.includes('Check '+current+' '),details);
    assert.match(await report(),new RegExp('Check '+old+'\\b'));
    assert.match(await report(),new RegExp('Check '+current+'\\b'));
  }
  await p.goto(pathToFileURL(html).href);
  await pick('choose',root+'cost.csv');
  await attach(a);
  assert.equal(await compare.count(),0);
  assert.equal(await el('checkInvoice').innerText(),'Check revised AWS invoice');
  assert.match(await el('another').innerText(),/another period/);
  await attach(b);
  assert.match(await text(),/narrowed by USD 1,800/);
  await pair(1,2);
  await compare.locator('summary').press('Enter');
  assert(await compare.locator('table').isVisible());
  assert.match(await compare.innerText(),/259,848/);
  await attach(b);
  await pair(1,3);
  assert.match(await text(),/Same invoice file checked again/);
  await click('setLimit');await p.fill('[name=limit]','230000');await p.fill('[name=end]','2025-04-30');
  await p.check('#budgetForm [name=matched]');await p.click('#budgetForm .primary');await idle();
  await pair(1,3);
  await attach(invalid);await pair(1,3);
  assert(await el('problem').isVisible());
  await click('prepare');
  const [d]=await Promise.all([p.waitForEvent('download'),(async()=>{
    await click('download');
    assert.match(await el('previousNote').textContent(),/Check 1/);
    await click('proceed');
  })()]);
  const full=fs.readFileSync(await d.path(),'utf8');
  assert(full.startsWith(await report()));
  assert.match(full,/Earlier AWS invoice/);
  assert.match(full,/Correct and resubmit.*Check 3/);
  assert.match(full,/261,792.*259,848.*-1,944/);
  assert.doesNotMatch(full,/261,793|same-name|9000000425/);
  await attach(c);await pair(3,4);
  assert.match(await text(),/USD 600.*resolved/);
  assert.doesNotMatch(await report(),/Earlier AWS|242,400/);
  assert.match(await report(),/10,000 over/);
  await attach(a);await pair(4,5);
  assert.match(await text(),/new pretax difference/i);
  await attach(file('237600','19008','256608'));
  assert.match(await text(),/higher.*lower/);
  assert.match(await text(),/unchanged/i);
  assert.doesNotMatch(await report(),/narrowed|resolved|savings of/);
  await attach(file('237600','19009','256609'));
  assert.match(await text(),/Tax rose by USD 1/);
  await attach(file('237601','19008','256609'));
  assert.match(await text(),/narrowed by USD 1/);
  assert.match(await report(),/total unchanged/i);
  console.log(engine,'distinct baseline, repeat, budget, hold, export, resolution, reversal and tax passed');
  await pick('replace',root+'cost.csv');
  assert.equal(await compare.count(),0);
  await attach(a);await attach(b);await attach(a);await pair(2,3);
  assert.match(await text(),/widened by USD 1,800/);
  await pick('replace',root+'cost.csv');
  await attach(a);await attach(invalid);await attach(c);await pair(1,2);
  await attach(invalid);await attach(c);await pair(1,3);
  assert.match(await report(),/USD 2,400.*resolved/);
  const noSeller=fs.readFileSync(root+'cost.csv','utf8')
    .replace(',bill/InvoicingEntity','').replaceAll(',"Amazon Web Services, Inc."','');
  await pick('replace',{name:'source.csv',mimeType:'text/csv',buffer:Buffer.from(noSeller)});
  const differentSeller={...c,buffer:Buffer.from(c.buffer.toString().replace('Amazon Web Services, Inc.','Another Seller'))};
  await attach(a);await attach(differentSeller);
  assert.match(await report(),/Pretax amounts agree/);
  assert.doesNotMatch(await report(),/resolved|Compared with|Another Seller/);
  assert.match(await report(),/issuer/);
  assert.equal(await compare.count(),0);
  await attach(differentSeller);
  assert.match(await report(),/issuer/);
  console.log(engine,'unbound AWS issuer withholds comparison while preserving individual checks');
  await click('clear');await p.click('[value=clear]');
  for (const id of ['invoice','summary','paper','previousNote']) assert.equal(await el(id).textContent(),'');
  const azure='evaluation/multi95/example/';
  await pick('choose',azure+'azure.csv');
  await attach(azure+'azure.json');
  const json=fs.readFileSync(azure+'azure.json','utf8');
  const azureFile=source=>({name:'azure.json',mimeType:'application/json',buffer:Buffer.from(source)});
  const corrected=json.replaceAll('189000','180000').replaceAll('204120','195120');
  await attach(azureFile(corrected));
  await pair(1,2);
  assert.match(await text(),/USD 9,000 pretax difference is resolved/);
  for (const other of [corrected.replace('BP-444','BP-555'),corrected.replaceAll('G95000425','G95000426'),
                       corrected.replace('USD','EUR'),corrected.replace('"value": 0','"value": 15')]) {
    await attach(azureFile(other));
    assert(await el('problem').isVisible());
    await pair(1,2);
    assert.doesNotMatch(await report(),/BP-444|CEDAR-427|G95000425/);
  }
  const tiny=corrected.replaceAll('180000','180000.000000000001').replaceAll('195120','195120.000000000001');
  await attach(azureFile(tiny));await pair(2,3);
  assert.match(await report(),/0\.000000000001 higher/);
  console.log(engine,'Azure resolution, profile, ID, currency, credits and exact fractional overage passed');
  assert.deepEqual(errors,[]);
  console.log(engine,'return, rejected middle file, repeated correction, reset and clear passed');
}
(async()=>{
 const browser=await require('playwright')[engine].launch();
 try {await run(browser)} finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
