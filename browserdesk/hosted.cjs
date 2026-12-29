// Only the temporary loopback certificate is self-signed. No external URLs.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const pw = require('playwright');
const [tour,app,bundle,engine='chromium',pin] = process.argv.slice(2);
for (const site of [tour,app]) assert(/^https:\/\/127\.0\.0\.1:\d+$/.test(site));
assert.notEqual(tour,app);
const marker = 'CedarReceipt';
const csv = amount=>({name:marker+'.csv',mimeType:'text/csv',buffer:Buffer.from(
  'date,provider,amount,currency\n2025-01-01,'+marker+','+amount+',USD\n')});
const trace = new RegExp(marker+'|72,?641\\.28|58,?913\\.17');
const download = app+'/yawn-spend-offline.zip';

async function inspect(browser) {
  const ctx = await browser.newContext({ignoreHTTPSErrors:engine!=='chromium',acceptDownloads:true,reducedMotion:'reduce'});
  const traffic=[],errors=[];
  ctx.on('request',r=>{if (!/^(blob|data):/.test(r.url())) traffic.push([r.method(),r.url()])});
  const p = await ctx.newPage();
  p.on('crash',()=>errors.push('lost page'));
  p.on('pageerror',()=>errors.push('page error'));
  p.on('console',m=>{if (trace.test(m.text())) errors.push('marker logged')});
  await p.addInitScript(()=>{
    window.cspFailures=[];
    document.addEventListener('securitypolicyviolation',e=>cspFailures.push(e.violatedDirective));
  });
  p.setDefaultTimeout(30000);
  const show=id=>p.locator('#'+id).waitFor({state:'visible'});
  const submit=f=>p.setInputFiles('#files',f);
  const cleared=async()=>{
    await show('start');
    assert.equal(p.url(),app+'/');
    assert(!trace.test(await p.title()));
    assert(!trace.test(await p.content()));
    assert.deepEqual(await p.evaluate(()=>[
      worker==null,pending===null,active===null,links.size,by('files').files.length,
      localStorage.length,sessionStorage.length,document.cookie,window.name,history.state,
      [...document.querySelectorAll('input')].some(el=>el.value && el.type!=='checkbox'),cspFailures
    ]),[true,true,true,0,0,0,0,'','',null,false,[]]);
    assert.deepEqual(await ctx.cookies(),[]);
    if (engine==='chromium') {
      assert.deepEqual(await p.evaluate(async()=>[(await indexedDB.databases()).length,
        (await caches.keys()).length,(await navigator.serviceWorker.getRegistrations()).length]),[0,0,0]);
    }
  };
  for (const path of ['/trust','/access','/guide']) {
    await p.goto(tour+path);
    assert.equal(await p.locator('#private-review a').getAttribute('href'),app+'/');
    assert.equal(await p.locator('input[type=file]').count(),0);
  }
  await p.goto(tour);
  assert.equal(await p.locator('input[type=file]').count(),0);
  await p.locator('a.inspect').click();
  await p.waitForURL(tour+'/review');
  assert.equal(await p.locator('input[type=file]').count(),0);
  const link=p.locator('#private-review a');
  assert.equal(await link.getAttribute('href'),app+'/');
  assert.equal(await link.getAttribute('rel'),'noopener noreferrer');
  await p.goBack();
  const response = p.waitForResponse(r=>r.url()===app+'/');
  await p.locator('a.primary').first().click();
  const headers=(await response).headers();
  assert.equal(headers['cache-control'],'no-store, no-transform');
  assert.equal(headers['referrer-policy'],'no-referrer');
  assert.equal(headers['x-frame-options'],'DENY');
  assert.equal(headers['set-cookie'],undefined);
  assert.match(headers['content-security-policy'],/frame-ancestors 'none'/);
  assert.match(headers['content-security-policy'],/connect-src 'none'/);
  await show('choose');
  assert.equal(await p.evaluate(()=>document.referrer),'');
  assert.equal(await p.locator('#offline a').getAttribute('href'),'/yawn-spend-offline.zip');
  if (engine==='chromium') {
    const ready=p.waitForEvent('download');
    await p.click('#offline a');
    const file=await ready;
    assert.equal(file.suggestedFilename(),'yawn-spend-offline.zip');
    assert(fs.readFileSync(await file.path()).equals(fs.readFileSync(bundle)));
  }
  for (const [method,address] of traffic) {
    assert.equal(method,'GET');
    assert(address.startsWith(tour+'/') || [app+'/',download].includes(address));
  }
  traffic.length=0;
  // WebKit offline emulation can also suppress local blob reads. Observe
  // requests in all engines, disconnect the other two after page load.
  if (engine!=='webkit') await ctx.setOffline(true);
  await submit(csv('72641.28'));
  await show('stop');
  await p.click('#stop');
  await cleared();
  await submit(csv('58913.17'));
  await show('total');
  assert.equal(await p.innerText('#total'),'USD 58,913.17');
  await p.click('#cite');
  assert((await p.innerText('#proof')).includes(marker));
  assert.equal(await p.locator('#files').getAttribute('accept'),'.csv,.tsv,.xlsx,.json,.gz,.yawn');
  // A saved review bypasses the picker filter. The compiled worker must
  // hold mislabeled sources without discarding the accepted review.
  for (const format of ['xlsx','csv.gz']) {
    const files=[{format,data:csv('72641.28').buffer.toString('base64')}];
    await submit({name:'prior.yawn',mimeType:'application/json',
      buffer:Buffer.from(JSON.stringify({version:1,files}))});
    await show('problem');
    assert.match(await p.innerText('#problem'),format==='xlsx'?/values-only XLSX/:/complete gzip/);
    assert.equal(await p.innerText('#total'),'USD 58,913.17');
  }
  const invalid=csv('72641.28');
  invalid.buffer=Buffer.concat([invalid.buffer,Buffer.from(',Total,1,USD\n')]);
  await submit(invalid);
  await show('problem');
  assert.match(await p.innerText('#problem'),/72641.28/);
  assert.equal(await p.innerText('#total'),'USD 58,913.17');
  await p.click('#clear');
  await p.locator('button[value=clear]').click();
  await cleared();
  await submit(csv('72641.28'));
  await show('stop');
  await p.click('#clear');
  await p.locator('button[value=clear]').click();
  await cleared();
  assert.deepEqual(traffic,[]);
  if (engine!=='webkit') await ctx.setOffline(false);
  await p.reload();
  await show('choose');
  await submit(csv('58913.17'));
  await show('total');
  await p.reload();
  await show('choose');
  await cleared();
  for (const [method,address] of traffic) assert.deepEqual([method,address],['GET',app+'/']);
  assert.deepEqual(errors,[]);
  console.log(engine,'HTTPS, transition, disclosures, startup cancellation, held replacement, clear, storage and reload passed');
  await ctx.close();
}

(async()=>{
  const browser = await pw[engine].launch(engine==='chromium' ?
    {args:['--ignore-certificate-errors-spki-list='+pin]} : {});
  try {await inspect(browser)} finally {await browser.close()}
})().catch(e=>{console.error(e); process.exitCode=1});
