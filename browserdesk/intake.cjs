// Exercise the offline worker, preview, source navigation and downloaded evidence.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {pathToFileURL} = require('node:url');
const [html='reports/distribution.html', kit] = process.argv.slice(2);
const csv = (name,rows) => ({name,mimeType:'text/csv',buffer:Buffer.from(rows.join('\n'))});
const service = (kind,values) => csv(kind+'.csv', [
  'source,document,account,scope,start,end,currency,basis,date,provider,line,amount',
  ...values.map((amount,i)=>[
    kind,'private-'+kind,'private-org','render','2025-04-01','2025-04-04','USD','service',
    '2025-04-0'+(i+1), kind==='usage'?'ALL':'Compute','private-line'+i,amount
  ].join(','))
]);
async function check(browser) {
  const page = await browser.newPage({offline:true,acceptDownloads:true,reducedMotion:'reduce'});
  const errors = [];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if (/^https?:/.test(r.url())) errors.push(r.url())});
  page.setDefaultTimeout(10000);
  await page.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  await page.goto(pathToFileURL(html).href);
  const pick = async files=>{
    const [picker] = await Promise.all([page.waitForEvent('filechooser'),page.click('#choose')]);
    await picker.setFiles(files);
  };
  const reset = async ()=>{
    await page.click('#clear');
    await page.click('[value=clear]');
    await page.waitForSelector('#choose');
    assert.equal(await page.textContent('#scopeSources'),'');
  };
  const audit = async ()=>{
    const issues = await page.evaluate(async()=>
      (await axe.run({runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']})).violations.map(v=>[v.id,v.nodes.map(n=>[n.target,n.failureSummary])]));
    assert.deepEqual(issues,[]);
  };
  await page.click('[data-intent=gap]');
  await pick(kit ? [kit+'/service-meter.csv',kit+'/service-offset.csv'] :
    [service('statement',[45000,45000,42600,47400]),service('usage',Array(4).fill(45000))]);
  await page.waitForSelector('#confirm');
  assert.equal(await page.locator('#scopeSources strong').count(),2);
  await audit();
  await page.click('#confirm');
  await page.waitForSelector('.offsets');
  assert.match(await page.innerText('#invoice'),/Equal totals hide daily differences/);
  assert.match(await page.innerText('#invoice'),/4,800/);
  assert.equal(await page.locator('.offsets tbody tr').count(),2);
  assert.equal(await page.isVisible('#keep'),false);
  assert.equal(await page.locator('#charges').evaluate(el=>el.hidden),true);
  if (process.env.DESK_SHOTS) await page.screenshot({path:process.env.DESK_SHOTS+'/offsets.png',fullPage:true});
  await audit();
  await page.setViewportSize({width:375,height:780});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  for (const [i,provider] of [[0,'Metered usage'],[1,'Compute']]) {
    await page.locator('.offsets button').nth(i).click();
    assert((await page.innerText('#proof .marked')).includes(provider));
  }
  await page.click('#prepare');
  const [download] = await Promise.all([page.waitForEvent('download'),page.click('#download')]);
  const report = fs.readFileSync(await download.path(),'utf8');
  for (const text of ['Net difference · USD 0','USD -2,400','USD +2,400','USD 4,800','No printed total']) {
    assert(report.includes(text),text);
  }
  assert(!report.includes('private-'));
  await reset();
  const [header, ...rows] = fs.readFileSync('evaluation/invoice94/example/cost.csv','utf8').trim().split(/\r?\n/);
  const months = kit ? ['cur-equal','cur-unique','cur-500','cur-501'].map(name=>kit+'/'+name+'.csv') : [];
  months.push(csv('hourly.csv',[header,...rows.flatMap(row=>Array.from({length:24},(_,i)=>{
    const hour = t=>String(t).padStart(2,'0');
    const fields = row.split(',');
    fields[0] += '-hour'+i;
    fields[7] = fields[7].slice(0,11)+hour(i)+':00:00Z';
    if (i<23) fields[8] = fields[7].slice(0,11)+hour(i+1)+':00:00Z';
    fields[10] = i<8?'333.34':'333.33';
    return fields.join(',');
  }))]));
  for (const file of months) {
    await page.click('[data-intent=invoice]');
    await pick(file);
    await page.click('#confirm');
    await page.waitForSelector('#total');
    assert.equal(await page.innerText('#total'),'USD 240,000');
    assert.equal(await page.locator('#charges').evaluate(el=>el.hidden),false);
    await page.click('#trace');
    await page.waitForSelector('#charges');
    await page.click('#cite');
    if (file===months.at(-1)) assert.equal(await page.locator('#proof tbody tr').count(),720);
    await reset();
  }
  const azure = 'evaluation/multi95/example/';
  const [columns,...lines] = fs.readFileSync(azure+'azure.csv','utf8').trim().split(/\r?\n/);
  const month = csv('usage.csv',[columns,...lines.flatMap(row=>Array.from({length:120},(_,i)=>{
    const fields = row.split(',');
    fields[7] = 'private-meter-'+i;
    fields[13] = '50';
    return fields.join(',');
  }))]);
  await page.click('[data-intent=invoice]');
  await pick(month);
  await page.waitForSelector('#confirm');
  assert.match(await page.innerText('#scopeSources'),/3600 records/);
  await page.click('#confirm');
  await page.waitForSelector('#total');
  assert.equal(await page.innerText('#total'),'USD 180,000');
  const [invoice] = await Promise.all([page.waitForEvent('filechooser'),page.click('#checkInvoice')]);
  await invoice.setFiles(azure+'azure.json');
  await page.waitForSelector('#invoice');
  assert.match(await page.innerText('#invoice'),/9,000/);
  assert(!/private-meter-|CEDAR-427|G95000425/.test(await page.innerText('body')));
  assert.deepEqual(errors,[]);
  console.log('Offline scope, daily exceptions, row navigation, downloads, native intake 720-hour AWS and 3,600-record Azure invoice review passed');
}
(async()=>{
  const browser = await require('playwright').chromium.launch();
  try { await check(browser); } finally { await browser.close(); }
})().catch(error=>{ console.error(error); process.exitCode=1; });
